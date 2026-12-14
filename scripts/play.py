"""One command to play on Windows (or anywhere with Docker): Minecraft server + bot sandbox + agent.

  python scripts/play.py                                   # continue in seed 0's world, 40 programs
  python scripts/play.py --task "1 stone_pickaxe" --fresh  # one task in a fresh world
  python scripts/play.py --config configs/experiments/efficient.yaml --budget 150 --seed-index 2

Needs: server/server-<version>.jar, Docker running, Ollama running, and `pip install PyYAML`.
Java 21+: from --java, JAVA_HOME, or the runtime the Minecraft launcher (also TLauncher) installed.
The server only listens on this PC (127.0.0.1). To watch, join localhost from Minecraft <version>.
Running it starts a Minecraft server, so you accept Mojang's EULA (https://aka.ms/MinecraftEULA).

Each world has its own folder, server/play-<version>-seed<seed>/, apart from the experiment runner's; --fresh only
deletes that. Several can run at once: give each its own --seed-index, --port and --bridge-port.
Everything it started is stopped at the end (or on Ctrl+C).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "server"
STATE = ROOT / "logs" / "bot_state"
IMAGE = "craftmind-sandbox"


def say(msg: str) -> None:
    print(f"[play {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def play_ops() -> list[str]:
    """Players to make operator in every play world: PLAY_OPS (comma-separated names) from the environment or .env.
    Kept out of git on purpose: it's your own Minecraft name. Names that aren't valid player names are skipped."""
    value = os.environ.get("PLAY_OPS")
    if value is None and (ROOT / ".env").exists():
        for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
            if line.startswith("PLAY_OPS="):
                value = line.split("=", 1)[1].split("#", 1)[0]
    return [n for n in (value or "").replace(" ", "").split(",") if re.fullmatch(r"[A-Za-z0-9_]{3,16}", n)]


def offline_uuid(name: str) -> str:
    """The UUID an offline-mode server gives a player: a version-3 UUID of "OfflinePlayer:<name>" (as Java's
    UUID.nameUUIDFromBytes). The console's `op <name>` can't be used for this: it looks the name up at Mojang and,
    if a paid account has that name, ops that account's UUID instead, which isn't the player who logs in."""
    h = bytearray(hashlib.md5(f"OfflinePlayer:{name}".encode()).digest())
    h[6] = h[6] & 0x0F | 0x30
    h[8] = h[8] & 0x3F | 0x80
    return str(uuid.UUID(bytes=bytes(h)))


def write_ops(home: Path, names: list[str]) -> None:
    """Put the names in home/ops.json (level 4) before the server starts, keeping other entries but replacing any
    earlier entry with the same name (an old one may carry a wrong, online UUID)."""
    path = home / "ops.json"
    try:
        ops = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    except ValueError:
        ops = []
    lower = {n.lower() for n in names}
    ops = [o for o in ops if str(o.get("name", "")).lower() not in lower]
    ops += [{"uuid": offline_uuid(n), "name": n, "level": 4, "bypassesPlayerLimit": False} for n in names]
    path.write_text(json.dumps(ops, indent=2) + "\n", encoding="utf-8")


def find_java(given: str | None) -> str:
    exe = "java.exe" if os.name == "nt" else "java"
    places = [given, os.environ.get("JAVA_HOME") and str(Path(os.environ["JAVA_HOME"]) / "bin" / exe)]
    # runtime/: the official launcher's Java; jre/: where Feather Client (and some other launchers) put theirs
    for launcher in (Path(os.environ.get("APPDATA", "")) / ".minecraft" / d for d in ("runtime", "jre")):
        if launcher.is_dir():
            places += sorted(map(str, launcher.rglob(exe)))
    places.append(shutil.which("java"))
    for p in filter(None, places):
        try:
            text = subprocess.run([p, "-version"], capture_output=True, text=True).stderr
            if int(text.split('"')[1].split(".")[0]) >= 21:
                return p
        except (OSError, IndexError, ValueError):
            continue
    raise SystemExit("No Java 21+ found: install it, or pass --java <path to java>")


def wait_for(what: str, check, seconds: float, proc: subprocess.Popen) -> None:
    end = time.time() + seconds
    while time.time() < end:
        if proc.poll() is not None:
            raise SystemExit(f"{what} stopped early (exit code {proc.returncode}); see logs/play/")
        try:
            if check():
                return
        except Exception:
            pass
        time.sleep(1)
    raise SystemExit(f"{what} was not ready within {seconds:.0f} s; see logs/play/")


def server_host() -> str:
    """The address the play server listens on. With Docker Desktop (Windows, macOS) the sandbox reaches the PC's
    127.0.0.1 through host.docker.internal. On Linux that name is the docker0 bridge (e.g. 172.17.0.1), so the server
    listens there: reachable from this PC and its containers, not from the local network."""
    if sys.platform != "linux":
        return "127.0.0.1"
    try:
        out = subprocess.run(["docker", "network", "inspect", "bridge", "--format", "{{(index .IPAM.Config 0).Gateway}}"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        out = ""
    return out or "172.17.0.1"


class World:
    """A Minecraft server and the bot sandbox for one seed, on their own ports and in their own folder.
    Used by main() below and by the command UI (ui/server.py). start() blocks until the bot is in the world."""

    def __init__(self, seed_index: int = 0, fresh: bool = False, port: int = 25575, bridge_port: int = 3055,
                 memory: str = "1536M", java: str | None = None, mc_version: str | None = None, build: bool = False):
        game = yaml.safe_load((ROOT / "configs" / "game.yaml").read_text(encoding="utf-8"))
        self.version = mc_version or str(game["minecraft_version"])
        self.seed = int(game["world_seeds"][seed_index])
        self.game, self.fresh, self.port, self.bridge_port = game, fresh, port, bridge_port
        self.memory, self.java_given, self.build = memory, java, build
        self.container = f"craftmind-bot-play-{bridge_port}"
        self.name = f"play-{self.version}-seed{self.seed}"
        self.out = ROOT / "logs" / "play" / self.name  # server.log and bot.log
        self.server = self.bot = None
        self.host = server_host()

    @property
    def join_address(self) -> str:
        """What to type in Minecraft's Multiplayer screen on this computer to watch the bot."""
        return f"{'localhost' if self.host == '127.0.0.1' else self.host}:{self.port}"

    @property
    def env(self) -> dict:
        """Environment for agent.main, so it talks to this world's bot."""
        return {**os.environ, "BOT_BRIDGE_PORT": str(self.bridge_port), "MC_VERSION": self.version, "PYTHONUTF8": "1"}

    def start(self) -> None:
        game = self.game
        jar = SERVER / f"server-{self.version}.jar"
        if not jar.exists():
            raise SystemExit(f"Missing {jar}: download the {self.version} server jar first")
        java = find_java(self.java_given)
        STATE.mkdir(parents=True, exist_ok=True)
        (ROOT / "skills" / "library").mkdir(parents=True, exist_ok=True)
        self.out.mkdir(parents=True, exist_ok=True)
        if self.fresh:
            shutil.rmtree(SERVER / self.name, ignore_errors=True)
            (STATE / f"memory-{self.name}.json").unlink(missing_ok=True)
        home = SERVER / self.name
        home.mkdir(exist_ok=True)
        (home / "eula.txt").write_text("eula=true\n")
        (home / "server.properties").write_text("\n".join([
            f"online-mode={str(game['online_mode']).lower()}", f"difficulty={game['difficulty']}", f"gamemode={game['gamemode']}",
            f"level-seed={self.seed}", "level-name=world", f"server-port={self.port}", f"server-ip={self.host}",
            "spawn-protection=0", "max-players=5", "view-distance=8", "simulation-distance=8",
            f"motd=CraftMind ({self.version}, seed {self.seed})"]) + "\n")
        ops = play_ops()
        if ops and not game["online_mode"]:   # online mode: the real UUIDs aren't ours to compute; op by hand there
            write_ops(home, ops)
            say(f"operator: {', '.join(ops)}")

        ready = threading.Event()
        say(f"server {self.version}, seed {self.seed}, port {self.port}")
        self.server = server = subprocess.Popen(
            [java, "-Xms512M", f"-Xmx{self.memory}", f"-DbundlerRepoDir={SERVER}", "-jar", str(jar), "nogui"], cwd=home,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace")

        def pump():
            with open(self.out / "server.log", "w", encoding="utf-8") as f:
                for line in server.stdout:
                    f.write(line)
                    f.flush()
                    if "Done (" in line:
                        ready.set()
        threading.Thread(target=pump, daemon=True).start()
        wait_for("the server", ready.is_set, 240, server)

        if self.build or subprocess.run(["docker", "image", "inspect", IMAGE], capture_output=True).returncode:
            say("building the bot image")
            subprocess.run(["docker", "build", "-q", "-f", "sandbox/Dockerfile", "-t", IMAGE, "."], cwd=ROOT, check=True)
        subprocess.run(["docker", "rm", "-f", self.container], capture_output=True)
        # The same sandbox as scripts/start_bot.sh: LLM-written code only ever runs in here.
        self.bot = subprocess.Popen(
            ["docker", "run", "--rm", "--init", "--stop-timeout", "10", "--name", self.container, "--read-only",
             "--tmpfs", "/tmp:rw,noexec,nosuid,size=16m", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
             "--memory", "1g", "--memory-swap", "1g", "--cpus", "2", "--pids-limit", "256",
             "--add-host", "host.docker.internal:host-gateway", "-p", f"127.0.0.1:{self.bridge_port}:3000",
             "-e", "MC_HOST=host.docker.internal", "-e", f"MC_PORT={self.port}", "-e", "BOT_BRIDGE_PORT=3000",
             "-e", "BRIDGE_HOST=0.0.0.0", "-e", "BOT_STATE_DIR=/app/state", "-e", f"WORLD_TAG={self.name}",
             "-e", f"MC_VERSION={self.version}",
             "-v", f"{STATE}:/app/state:rw", "-v", f"{ROOT / 'configs' / 'game.yaml'}:/app/configs/game.yaml:ro",
             "-v", f"{ROOT / 'skills' / 'library'}:/app/skills/library:ro", IMAGE],
            stdout=open(self.out / "bot.log", "w", encoding="utf-8"), stderr=subprocess.STDOUT)

        def connected():
            with urllib.request.urlopen(f"http://127.0.0.1:{self.bridge_port}/health", timeout=3) as r:
                return json.load(r).get("connected")
        wait_for("the bot", connected, 120, self.bot)
        say("the bot is in the world")

    def stop(self) -> None:
        """Stops whatever start() got going (safe to call more than once)."""
        if self.bot:
            subprocess.run(["docker", "stop", "-t", "10", self.container], capture_output=True)
            self.bot = None
        server, self.server = self.server, None
        if server and server.poll() is None:
            try:
                server.stdin.write("stop\n")
                server.stdin.flush()
                server.wait(60)
            except (OSError, subprocess.TimeoutExpired):
                server.kill()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed-index", type=int, default=0, help="which of configs/game.yaml's world_seeds")
    ap.add_argument("--fresh", action="store_true", help="delete this seed's play world first")
    ap.add_argument("--port", type=int, default=25575, help="Minecraft port (not 25565, so it can't clash with your own world)")
    ap.add_argument("--bridge-port", type=int, default=3055)
    ap.add_argument("--memory", default="1536M", help="server memory")
    ap.add_argument("--java")
    ap.add_argument("--mc-version", help="another Minecraft version, e.g. 1.21.11 to watch from a client of that version")
    ap.add_argument("--build", action="store_true", help="rebuild the bot image (after changing bot/src)")
    ap.add_argument("--watch-seconds", type=int, default=0, help="keep the world open this long after the agent ends")
    ap.add_argument("agent", nargs=argparse.REMAINDER, help="the rest goes to agent.main")
    args, rest = ap.parse_known_args()
    agent_args = rest + args.agent

    world = World(args.seed_index, args.fresh, args.port, args.bridge_port, args.memory, args.java, args.mc_version, args.build)
    try:
        world.start()
        say("starting the agent")
        code = subprocess.run([sys.executable, "-u", "-m", "agent.main", "--seed", str(world.seed), *agent_args],
                              cwd=ROOT, env=world.env).returncode
        if args.watch_seconds:
            say(f"keeping the world open for {args.watch_seconds} s")
            time.sleep(args.watch_seconds)
        return code
    except KeyboardInterrupt:
        say("stopping")
        return 130
    finally:
        world.stop()


if __name__ == "__main__":
    sys.exit(main())
