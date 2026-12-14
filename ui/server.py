"""A small local web page for telling the bot what to do: "go mine diamonds", "get some wood", ...

  .venv/bin/python -m ui.server                 # then open http://127.0.0.1:8765
  .venv/bin/python -m ui.server --port 8800 --bridge-port 3056 --mc-port 25576

It starts its own world with scripts/play.py's World (own ports and world folder, so it never touches the experiment
runner's server on 25565 or bot on 3100), reads each command into one "obtain N item" task (ui/commands.py), and
runs agent.main --task for it, streaming what the agent prints. Needs Ollama running, Docker, and Java 21.

Only listens on 127.0.0.1. One task runs at a time; more wait in a queue. Stop asks the agent to finish its current
program (as the experiment runner's time limit does); pressing it again kills the agent.

The map's terrain is read from the world's own saved region files (ui/terrain.py; the server is asked to save-all at
most every 20 s while the page looks). "Navigate here" runs the bot's moveTo primitive through the bridge's /execute,
20 s at a time, until the bot is there, stops getting closer, or the pathfinder finds no way. Home and waypoints are
kept per world in logs/ui-places.json.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ui import commands
from ui.seedmap import PROGRAM as SEEDMAP_PROGRAM, SeedMap
from ui.terrain import Terrain

ROOT = Path(__file__).resolve().parent.parent
PAGE = Path(__file__).with_name("index.html")
CONFIGS = {"efficient": ROOT / "configs" / "experiments" / "efficient.yaml",
           "full": ROOT / "configs" / "experiments" / "full.yaml"}
MAX_BUDGET = 300
FONTS = Path(__file__).with_name("fonts")
# Minecraft's own textures, from the bot's prismarine-viewer dependency (nothing is downloaded).
TEXTURES = ROOT / "bot" / "node_modules" / "prismarine-viewer" / "public" / "textures" / "1.21.1"
NAME = re.compile(r"^[a-z0-9_]{1,64}$")
PLACES = ROOT / "logs" / "ui-places.json"
# Structures the page can look for: kind -> (what `locate structure` takes, a label). The server's own answer, from the seed.
STRUCTURES = {"village": ("#minecraft:village", "village"), "mineshaft": ("#minecraft:mineshaft", "mineshaft"),
              "ruined_portal": ("#minecraft:ruined_portal", "ruined portal"), "shipwreck": ("#minecraft:shipwreck", "shipwreck"),
              "ocean_ruin": ("#minecraft:ocean_ruin", "ocean ruin"), "desert_pyramid": ("minecraft:desert_pyramid", "desert temple"),
              "jungle_pyramid": ("minecraft:jungle_pyramid", "jungle temple"), "igloo": ("minecraft:igloo", "igloo"),
              "swamp_hut": ("minecraft:swamp_hut", "witch hut"), "pillager_outpost": ("minecraft:pillager_outpost", "pillager outpost"),
              "trial_chambers": ("minecraft:trial_chambers", "trial chambers"), "stronghold": ("minecraft:stronghold", "stronghold")}
LOCATED = re.compile(r"The nearest (.+?) is at \[(-?\d+), ~, (-?\d+)\] \((\d+) blocks away\)")
NOT_FOUND = re.compile(r"Could not find a structure|There is no structure|Unknown or incomplete command|No entity was found|An unexpected error")
NAV_STEP_MS = 20_000   # one moveTo program; short, so a cancel takes effect quickly
NAV_MAX_STEPS = 45     # 15 minutes at most


def texture(kind: str, name: str) -> Path | None:
    """The PNG for an item (falling back to its block's face) or a HUD sprite, or None."""
    if not (NAME.match(name) or (kind == "entity" and re.fullmatch(r"[a-z_]{1,32}/[a-z_]{1,32}", name))):
        return None
    if kind == "item":
        tries = [f"items/{name}.png", f"blocks/{name}.png", f"blocks/{name}_front.png", f"blocks/{name}_side.png",
                 f"blocks/{name}_top.png", f"blocks/{name.removesuffix('s')}.png"]
    elif kind == "entity":   # mob skins, for the map's markers (one folder level at most, checked by the route)
        tries = [f"entity/{name}.png"]
    elif kind == "hud":
        tries = [f"gui/sprites/hud/{name}.png", f"gui/sprites/hud/heart/{name}.png"]
    else:
        return None
    return next((TEXTURES / t for t in tries if (TEXTURES / t).is_file()), None)


def load_play():
    """scripts/play.py as a module (scripts/ isn't a package)."""
    spec = importlib.util.spec_from_file_location("play", ROOT / "scripts" / "play.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class App:
    def __init__(self, mc_port: int, bridge_port: int):
        self.mc_port, self.bridge_port = mc_port, bridge_port
        self.lock = threading.Lock()
        self.lines: deque[dict] = deque(maxlen=2000)
        self.subscribers: list[queue.Queue] = []
        self.play = load_play()
        self.play.say = lambda msg: self.emit("world", msg)  # World's progress goes to the page too
        self.world = None
        self.world_status = "off"  # off | starting | on | stopping | error
        self.agent: subprocess.Popen | None = None
        self.task: dict | None = None
        self.stop_asked = False
        self._items = None
        self._llm = None
        self.queue: list[dict] = []   # tasks waiting their turn
        self.next_id = 1
        self.nav: dict | None = None   # the walk in progress
        self._terrain: Terrain | None = None
        self._seedmap: SeedMap | None = None
        self.locate_lock = threading.Lock()
        self.console_lock = threading.Lock()   # one writer at a time on the server's stdin
        self.reveal_job: dict | None = None
        self.reveal_pause = (2.0, 1.5)   # seconds: let the server generate, then let save-all write
        self._saved_at = 0.0
        import yaml
        self.seeds = list(yaml.safe_load((ROOT / "configs" / "game.yaml").read_text())["world_seeds"])

    # ---- events --------------------------------------------------------------
    def emit(self, kind: str, text: str) -> None:
        row = {"t": time.strftime("%H:%M:%S"), "kind": kind, "text": text.rstrip("\n")}
        with self.lock:
            self.lines.append(row)
            subs = list(self.subscribers)
        for q in subs:
            q.put(row)
        print(f"[{row['t']}] {kind}: {row['text']}", flush=True)

    def state(self) -> dict:
        w = self.world
        return {"world": self.world_status, "seed": w.seed if w else None, "version": w.version if w else None,
                "mc_port": self.mc_port, "join": w.join_address if w else None, "agent": self.agent is not None and self.agent.poll() is None,
                "task": self.task, "stopping": self.stop_asked, "seeds": self.seeds,
                "nav": {k: v for k, v in self.nav.items() if k != "cancel"} if self.nav else None,
                "queue": [dict(q) for q in self.queue], "busy": self.busy(),
                "reveal": {k: v for k, v in self.reveal_job.items() if k != "cancel"} if self.reveal_job else None,
                "seedmap": SEEDMAP_PROGRAM.is_file()}

    def busy(self) -> bool:
        return (self.agent is not None and self.agent.poll() is None) or self.nav is not None

    # ---- game data and the model (loaded on first use) -------------------------
    @property
    def items(self):
        if self._items is None:
            from agent.mcdata import game_data
            self._items = game_data().items
        return self._items

    @property
    def llm(self):
        if self._llm is None:
            from agent.config import load_config
            from agent.llm.client import LLMClient
            cfg = load_config(CONFIGS["efficient"])
            self._llm = LLMClient(cfg.llm_url, cfg.model, temperature=0.0, num_ctx=2048, num_predict=96,
                                  keep_alive=cfg.keep_alive, timeout_s=120)
        return self._llm

    # ---- the world -------------------------------------------------------------
    def start_world(self, seed_index: int, fresh: bool) -> str | None:
        with self.lock:
            if self.world_status in ("starting", "on", "stopping"):
                return f"the world is {self.world_status}"
            self.world_status = "starting"
        self.world = self.play.World(seed_index=seed_index, fresh=fresh, port=self.mc_port, bridge_port=self.bridge_port)

        def go():
            try:
                self.world.start()
            except BaseException as e:  # SystemExit from wait_for/find_java too
                if self.world_status != "starting":
                    return  # stopped by hand while starting: stop_world() takes care of it
                self.emit("error", f"the world didn't start: {e}")
                self.world.stop()
                self.world_status = "error"
                return
            if self.world_status != "starting":
                return
            self.world_status = "on"
            self.emit("world", f"ready: join {self.world.join_address} from Minecraft {self.world.version} to watch")
        threading.Thread(target=go, daemon=True).start()
        return None

    def stop_world(self) -> str | None:
        if self.world_status not in ("on", "error", "starting"):
            return "the world isn't running"
        self.stop_agent(force=True)
        if self.reveal_job:
            self.reveal_job["cancel"] = True
        with self.lock:
            dropped, self.queue = self.queue, []
        if self.nav:
            self.nav["cancel"] = True
        for job in dropped:
            self.emit("queue", json.dumps({"op": "remove", "id": job["id"]}))
        self.world_status = "stopping"

        def go():
            self.world.stop()
            self.world_status = "off"
            self.emit("world", "stopped")
        threading.Thread(target=go, daemon=True).start()
        return None

    def observe(self) -> dict | None:
        if self.world_status != "on":
            return None
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.bridge_port}/observe", timeout=3) as r:
                return json.load(r)
        except (OSError, ValueError):
            return None

    def bot_status(self) -> dict | None:
        """The bridge's /status (facing, armour, air, XP, day), or None: no bot, or a bot from before /status existed."""
        if self.world_status != "on":
            return None
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.bridge_port}/status", timeout=3) as r:
                return json.load(r)
        except (OSError, ValueError):
            return None

    # ---- the agent -------------------------------------------------------------
    def run_task(self, item: str, count: int, budget: int, config: str, text: str = "") -> str | None:
        if self.world_status != "on":
            return "start the world first"
        if item not in self.items:
            return f"{item!r} isn't a Minecraft item"
        if not (1 <= count <= commands.MAX_COUNT) or not (1 <= budget <= MAX_BUDGET) or config not in CONFIGS:
            return "count must be 1-64, budget 1-300, config efficient or full"
        with self.lock:
            if self.busy():
                return self._enqueue({"kind": "obtain", "item": item, "count": count, "budget": budget, "config": config,
                                      "text": text, "label": f"{count} {item.replace('_', ' ')}"})
            run_id = f"ui-{time.strftime('%Y%m%d-%H%M%S')}_{config}_{count}-{item}"
            cmd = [sys.executable, "-u", "-m", "agent.main", "--config", str(CONFIGS[config]), "--seed", str(self.world.seed),
                   "--task", f"{count} {item}", "--budget", str(budget), "--run-id", run_id]
            self.agent = subprocess.Popen(cmd, cwd=ROOT, env=self.world.env, stdout=subprocess.PIPE,
                                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
            self.task = {"item": item, "count": count, "budget": budget, "config": config, "run_id": run_id}
            self.stop_asked = False
            proc = self.agent
        if text:
            self.emit("command", text[:300])  # what was typed, so a reloaded page can show the conversation again
        self.emit("task", f"{count} {item} (budget {budget}, {config}); logs in logs/{run_id}")

        def pump():
            for line in proc.stdout:
                if line.strip():
                    self.emit("agent", line)
            code = proc.wait()
            self.emit("task", "finished" if code == 0 else f"ended (exit {code})")
            self._next()
        threading.Thread(target=pump, daemon=True).start()
        return None

    def stop_agent(self, force: bool = False) -> str | None:
        proc = self.agent
        if proc is None or proc.poll() is not None:
            return "the bot isn't on a task"
        if self.stop_asked or force:
            proc.kill()
            self.emit("task", "killed")
        else:
            proc.send_signal(signal.SIGTERM)  # agent.main finishes the program it is running, then stops
            self.stop_asked = True
            if os.name == "nt":   # on Windows SIGTERM is TerminateProcess: the agent ends at once
                self.emit("task", "stopping now (on Windows the agent can't finish its current program first)")
            else:
                self.emit("task", "stopping after the current program (press Stop again to kill it now)")
        return None

    # ---- the queue ---------------------------------------------------------------
    def _enqueue(self, job: dict) -> None:
        """Called with self.lock held. Returns None: queueing isn't an error."""
        job = {"id": self.next_id, **job}
        self.next_id += 1
        self.queue.append(job)
        threading.Thread(target=self.emit, args=("queue", json.dumps({"op": "add", **job})), daemon=True).start()
        return None

    def unqueue(self, job_id: int) -> str | None:
        with self.lock:
            job = next((q for q in self.queue if q["id"] == job_id), None)
            if not job:
                return "that task isn't waiting any more"
            self.queue.remove(job)
        self.emit("queue", json.dumps({"op": "remove", "id": job_id}))
        return None

    def _next(self) -> None:
        with self.lock:
            if self.busy() or not self.queue or self.world_status != "on":
                return
            job = self.queue.pop(0)
        self.emit("queue", json.dumps({"op": "start", "id": job["id"]}))
        if job["kind"] == "obtain":
            err = self.run_task(job["item"], job["count"], job["budget"], job["config"])
        else:
            err = self.navigate(job["x"], job["y"], job["z"], job["label"])
        if err:
            self.emit("error", f"couldn't start the queued task ({job['label']}): {err}")
            self._next()

    # ---- the map: terrain, places, walking ------------------------------------------------
    @property
    def terrain(self) -> Terrain | None:
        if not self.world:
            return None
        region = self.play.SERVER / self.world.name / "world" / "region"
        if self._terrain is None or self._terrain.dir != region:
            self._terrain = Terrain(region)
        return self._terrain

    @property
    def seedmap(self) -> SeedMap | None:
        """The world's predicted map (from the seed alone), or None when there's no world. Usable while
        the world is still starting: the prediction needs only the seed."""
        if not self.world:
            return None
        key = (self.world.seed, self.world.version)
        if self._seedmap is None or (self._seedmap.seed, self._seedmap.version) != key:
            self._seedmap = SeedMap(*key)
        return self._seedmap

    def save_world(self) -> None:
        """Ask the server to write its chunks (at most every 20 s), so the region files show the newest terrain."""
        srv = self.world.server if self.world else None
        if self.world_status != "on" or not srv or srv.poll() is not None or time.time() - self._saved_at < 20:
            return
        self._saved_at = time.time()
        try:
            with self.console_lock:
                srv.stdin.write("save-all\n")
                srv.stdin.flush()
        except (OSError, ValueError):
            pass

    def _places_all(self) -> dict:
        try:
            return json.loads(PLACES.read_text())
        except (OSError, ValueError):
            return {}

    def places(self) -> dict:
        if not self.world:
            return {"home": None, "waypoints": [], "structures": []}
        return {"home": None, "waypoints": [], "structures": [], **self._places_all().get(self.world.name, {})}

    def locate(self, kind: str) -> dict | str:
        """Ask the Minecraft server where the nearest structure of `kind` is, from the bot's position (`locate structure`
        on the console; the answer comes from the world's seed). Returns {kind, name, label, x, z, distance} or an error."""
        if kind not in STRUCTURES:
            return f"I can't look for {kind!r}"
        srv = self.world.server if self.world else None
        if self.world_status != "on" or not srv or srv.poll() is not None:
            return "start the world first"
        log = self.world.out / "server.log"
        name = (self.bot_status() or {}).get("username") or "CraftMindBot"
        with self.locate_lock:
            start = log.stat().st_size if log.exists() else 0
            try:
                with self.console_lock:
                    srv.stdin.write(f"execute at {name} run locate structure {STRUCTURES[kind][0]}\n")
                    srv.stdin.flush()
            except (OSError, ValueError) as e:
                return f"couldn't talk to the server ({e})"
            deadline = time.time() + 45
            while time.time() < deadline:
                time.sleep(.25)
                try:
                    with open(log, encoding="utf-8", errors="replace") as f:
                        f.seek(start)
                        new = f.read()
                except OSError:
                    continue
                m = LOCATED.search(new)
                if m:
                    ids = re.findall(r"(?<!#)minecraft:([a-z_]+)", m.group(1))
                    found = {"kind": kind, "name": ids[0] if ids else kind, "label": STRUCTURES[kind][1],
                             "x": int(m.group(2)), "z": int(m.group(3)), "distance": int(m.group(4))}
                    self._remember_structure(found)
                    return found
                if NOT_FOUND.search(new):
                    return f"the server found no {STRUCTURES[kind][1]} near the bot"
            return "the server didn't answer in time"

    # ---- revealing terrain: the server generates chunks ahead of the bot ---------------------
    REVEAL_TILE = 16   # chunks per side of one forceload (16 x 16 = 256, the command's limit)

    def _console(self, cmd: str) -> int:
        """Send a console command; returns the server log's size before it, to read the reply from."""
        log = self.world.out / "server.log"
        with self.console_lock:
            start = log.stat().st_size if log.exists() else 0
            self.world.server.stdin.write(cmd + "\n")
            self.world.server.stdin.flush()
        return start

    def _reply(self, start: int, ok: re.Pattern, bad: re.Pattern, timeout: float) -> str | None:
        """The first log line after `start` matching ok (returned) or bad (raises), or None on timeout."""
        log, deadline = self.world.out / "server.log", time.time() + timeout
        while time.time() < deadline:
            time.sleep(.25)
            try:
                with open(log, encoding="utf-8", errors="replace") as f:
                    f.seek(start)
                    new = f.read()
            except OSError:
                continue
            if (m := bad.search(new)):
                raise RuntimeError(new[m.start():].splitlines()[0])
            if (m := ok.search(new)):
                return m.group(0)
        return None

    def reveal(self, x: float, z: float, radius: int) -> str | None:
        """Generate the terrain within `radius` blocks of (x, z) (a square), so the map shows it before the bot goes there.
        The world generator makes exactly the chunks the bot would find; the bot itself learns nothing from it."""
        if self.world_status != "on" or not self.world.server or self.world.server.poll() is not None:
            return "start the world first"
        if radius not in (128, 256, 384):
            return "radius must be 128, 256 or 384 blocks"
        if self.reveal_job:
            return "terrain is already being revealed"
        cx0, cz0, cx1, cz1 = (int(x) - radius) >> 4, (int(z) - radius) >> 4, (int(x) + radius) >> 4, (int(z) + radius) >> 4
        T = self.REVEAL_TILE
        tiles = [(tx, tz, min(tx + T - 1, cx1), min(tz + T - 1, cz1)) for tz in range(cz0, cz1 + 1, T) for tx in range(cx0, cx1 + 1, T)]
        self.reveal_job = job = {"total": (cx1 - cx0 + 1) * (cz1 - cz0 + 1), "done": 0, "cancel": False,
                                 "box": [cx0, cz0, cx1, cz1], "tiles": len(tiles)}
        threading.Thread(target=self._reveal, args=(job, tiles), daemon=True).start()
        return None

    def cancel_reveal(self) -> str | None:
        if not self.reveal_job:
            return "nothing is being revealed"
        self.reveal_job["cancel"] = True
        return None

    def _saved(self, box) -> int:
        """How many chunks in box the region files hold (fully generated)."""
        cx0, cz0, cx1, cz1 = box
        n = 0
        for cz0_ in range(cz0, cz1 + 1, 30):
            for cx0_ in range(cx0, cx1 + 1, 30):
                n += len(self.terrain.chunks(cx0_, cz0_, min(cx0_ + 29, cx1), min(cz0_ + 29, cz1)))
        return n

    def _reveal(self, job: dict, tiles: list) -> None:
        emit = lambda op, **kw: self.emit("reveal", json.dumps({"op": op, "total": job["total"], "done": job["done"], **kw}))
        added = re.compile(r"Marked \d+ chunks? in .* to be force loaded|Marked chunk .* to be force loaded|No chunks were marked")
        refused = re.compile(r"Too many chunks in the specified area.*|Position is out of the world.*|Unknown or incomplete command.*")
        outcome = ("done", "")
        try:
            emit("start", box=job["box"])
            before = {t: self._saved(t) for t in tiles}
            counts = dict(before)   # chunks saved so far, per tile
            job["done"] = sum(counts.values())
            emit("progress")
            for t in tiles:
                if job["cancel"] or self.world_status != "on":
                    outcome = ("cancelled", "Stopped on request." if job["cancel"] else "The world stopped.")
                    break
                size = (t[2] - t[0] + 1) * (t[3] - t[1] + 1)
                if before[t] >= size:
                    continue   # already generated
                area = f"{t[0] * 16} {t[1] * 16} {t[2] * 16 + 15} {t[3] * 16 + 15}"
                try:   # the server generates the chunks over the next ticks; saving writes them to the region files
                    # The server loads (and generates) the whole tile before it replies: about 20 s for a
                    # new 16 x 16 tile on a laptop, so 15 s wasn't enough (live test, CHANGELOG §52).
                    if self._reply(self._console(f"forceload add {area}"), added, refused, 120) is None:
                        raise RuntimeError("the server didn't confirm the forceload")
                    deadline, have = time.time() + 120, before[t]
                    while time.time() < deadline and not job["cancel"]:
                        time.sleep(self.reveal_pause[0])
                        self._console("save-all")
                        time.sleep(self.reveal_pause[1])
                        have = counts[t] = self._saved(t)
                        job["done"] = sum(counts.values())
                        emit("progress")
                        if have >= size:
                            break
                    else:
                        if not job["cancel"]:
                            raise RuntimeError(f"only {have} of {size} chunks were generated in 2 minutes")
                finally:
                    self._console(f"forceload remove {area}")   # let the server unload them again
        except (RuntimeError, OSError, ValueError) as e:
            outcome = ("failed", str(e))
        finally:
            self.reveal_job = None
            emit(outcome[0], why=outcome[1])

    def _remember_structure(self, found: dict) -> None:
        everything = self._places_all()
        mine = {"home": None, "waypoints": [], "structures": [], **everything.get(self.world.name, {})}
        mine["structures"] = [s for s in mine["structures"] if (s["x"], s["z"]) != (found["x"], found["z"])] + \
                             [{k: found[k] for k in ("kind", "name", "label", "x", "z")}]
        everything[self.world.name] = mine
        PLACES.parent.mkdir(parents=True, exist_ok=True)
        PLACES.write_text(json.dumps(everything, indent=1))
        self.emit("places", json.dumps({"op": "structure", **found}))

    def edit_places(self, op: str, name: str, x: int, y: int, z: int) -> str | None:
        if not self.world:
            return "start a world first"
        everything = self._places_all()
        mine = {"home": None, "waypoints": [], "structures": [], **everything.get(self.world.name, {})}
        name = re.sub(r"\s+", " ", name).strip()[:40]
        if op == "home":
            mine["home"] = {"x": x, "y": y, "z": z}
        elif op == "add":
            if not name:
                return "give the waypoint a name"
            mine["waypoints"] = [w for w in mine["waypoints"] if w["name"].lower() != name.lower()] + [{"name": name, "x": x, "y": y, "z": z}]
        elif op == "remove":
            mine["waypoints"] = [w for w in mine["waypoints"] if w["name"].lower() != name.lower()]
        elif op == "unhome":
            mine["home"] = None
        else:
            return "unknown change"
        everything[self.world.name] = mine
        PLACES.parent.mkdir(parents=True, exist_ok=True)
        PLACES.write_text(json.dumps(everything, indent=1))
        self.emit("places", json.dumps({"op": op, "name": name, "x": x, "y": y, "z": z}))
        return None

    def surface_y(self, x: int, z: int) -> int | None:
        """Where the bot would stand on that column: on top of its top block (or on the water).
        None under tree leaves: the heightmap counts the canopy, which the bot can't stand on from the
        forest floor, so the walk goes by x and z (moveToXZ) and the pathfinder finds the ground."""
        col = self.terrain.column(x, z) if self.terrain else None
        if col is None or (col["name"].endswith("_leaves") and self.bot_status() is not None):
            return None
        return col["y"] + 1

    def navigate(self, x: int, y: int | None, z: int, label: str = "", text: str = "") -> str | None:
        if self.world_status != "on":
            return "start the world first"
        if not (abs(x) < 29_999_000 and abs(z) < 29_999_000):
            return "that's outside the world"
        if y is None:
            y = self.surface_y(x, z)
            if y is None and self.bot_status() is None:
                return ("that spot hasn't been explored, so its height isn't known, and this bot can't walk to a spot "
                        "without one (moveToXZ comes with the bot-status update): pick a spot on the map's terrain or give x y z")
        if y is not None and not -64 <= y <= 320:
            return "y must be between -64 and 320"
        label = label or f"{x} {'?' if y is None else y} {z}"
        with self.lock:
            if self.busy():
                return self._enqueue({"kind": "navigate", "x": x, "y": y, "z": z, "label": label, "text": text})
            self.nav = {"x": x, "y": y, "z": z, "label": label, "cancel": False}
        if text:
            self.emit("command", text[:300])
        threading.Thread(target=self._walk, args=(self.nav,), daemon=True).start()
        return None

    def cancel_nav(self) -> str | None:
        if not self.nav:
            return "the bot isn't walking anywhere"
        self.nav["cancel"] = True
        self.emit("nav", json.dumps({"op": "cancelling"}))
        return None

    def _execute(self, code: str, timeout_ms: int) -> dict:
        req = urllib.request.Request(f"http://127.0.0.1:{self.bridge_port}/execute",
                                     json.dumps({"task": "navigate (command page)", "code": code, "timeout_ms": timeout_ms}).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout_ms / 1000 + 15) as r:
            return json.load(r)

    def _walk(self, nav: dict) -> None:
        x, y, z = nav["x"], nav["y"], nav["z"]
        dist = (lambda p: math.dist((p["x"], p["z"]), (x + .5, z + .5))) if y is None else \
               (lambda p: math.dist((p["x"], p["y"], p["z"]), (x + .5, y, z + .5)))
        code = f"return await moveToXZ({x}, {z}, 3)" if y is None else f"return await moveTo({x}, {y}, {z}, 2)"
        start = (self.observe() or {}).get("position")
        self.emit("nav", json.dumps({"op": "start", "x": x, "y": y, "z": z, "label": nav["label"],
                                     "from": start, "dist": round(dist(start), 1) if start else None}))
        best, stalls, outcome = dist(start) if start else math.inf, 0, None
        try:
            for _ in range(NAV_MAX_STEPS):
                if nav["cancel"]:
                    outcome = ("cancelled", "Stopped on request.")
                    break
                try:
                    res = self._execute(code, NAV_STEP_MS)
                except urllib.error.HTTPError as e:
                    outcome = ("failed", "The bot is busy with another program." if e.code == 409 else f"The bridge refused ({e.code}).")
                    break
                except OSError as e:
                    outcome = ("failed", f"Couldn't reach the bot ({e}).")
                    break
                pos = (res.get("observation") or {}).get("position")
                d = dist(pos) if pos else math.inf
                self.emit("nav", json.dumps({"op": "progress", "pos": pos, "dist": round(d, 1)}))
                err = res.get("error") or {}
                kind, msg = err.get("type", ""), str(err.get("message") or "")
                # A death while the body is already fighting keeps the error type "Interrupted", so look at
                # the program's events too (the bridge always records a "death" event). Checked before
                # arrival: a respawn near the target isn't arriving.
                if kind == "Death" or any(ev.get("type") == "death" for ev in res.get("events") or []):
                    outcome = ("failed", "The bot died on the way.")
                    break
                if res.get("success") or d <= (4 if y is None else 3):
                    outcome = ("arrived", f"Arrived within {max(d, 0):.0f} blocks.")
                    break
                if kind in ("Timeout", "Interrupted") or "took too long" in msg:
                    if d < best - 1.5:   # still getting closer: keep going
                        best, stalls = d, 0
                        continue
                    stalls += 1
                    if stalls >= 3:
                        outcome = ("failed", f"It stopped getting closer ({d:.0f} blocks away). The way may be blocked.")
                        break
                    continue
                outcome = ("failed", f"The pathfinder couldn't get there: {msg or kind}")
                break
            else:
                outcome = ("failed", "It didn't get there in 15 minutes.")
        finally:
            op, why = outcome or ("failed", "Navigation stopped unexpectedly.")
            self.emit("nav", json.dumps({"op": op, "why": why}))
            self.nav = None
            self._next()

    def resolve(self, text: str) -> dict:
        """What a command asks for: {"tasks": [...]} (each obtain or navigate) or {"error"}."""
        parts = commands.split_parts(text) or [text]
        tasks = []
        for part in parts:
            move = commands.parse_move(part, [w["name"] for w in self.places()["waypoints"]])
            if move is None:
                found = commands.parse(part, self.items, self.llm)
                if "error" in found:
                    return found
                tasks.append({"kind": "obtain", **found})
                continue
            if "error" in move:
                return move
            if "place" in move:
                home = self.places()["home"]
                if not home:
                    return {"error": "There's no home set yet. Click a spot on the map and choose Set as home."}
                tasks.append({"kind": "navigate", **home, "label": "home", "how": "rules"})
            elif "structure" in move:
                if self.world_status != "on":
                    return {"error": "Start the world first, so the server can look it up."}
                found = self.locate(move["structure"])
                if isinstance(found, str):
                    return {"error": found[0].upper() + found[1:] + "."}
                y = self.surface_y(found["x"], found["z"])
                tasks.append({"kind": "navigate", "x": found["x"], "y": y, "z": found["z"], "how": "server",
                              "label": f"nearest {found['label']}", "structure": found["kind"],
                              "why": f"{found['name'].replace('_', ' ')}, {found['distance']} blocks away (located by the server)"})
            elif "waypoint" in move:
                w = next(w for w in self.places()["waypoints"] if w["name"] == move["waypoint"])
                tasks.append({"kind": "navigate", "x": w["x"], "y": w["y"], "z": w["z"], "label": w["name"], "how": "rules"})
            elif "coords" in move:
                x, y, z = move["coords"]
                if y is None:
                    if self.world_status != "on":
                        return {"error": "Start the world first, so I can look up that spot's height."}
                    y = self.surface_y(x, z)
                    if y is None:
                        return {"error": f"{x}, {z} hasn't been explored, so I don't know its height. Give x y z."}
                tasks.append({"kind": "navigate", "x": x, "y": y, "z": z, "label": f"{x} {y} {z}", "how": "rules"})
            else:
                obs = self.observe()
                if not obs or not self.terrain:
                    return {"error": "Start the world first, so I can look at the map."}
                p = obs["position"]
                spot = self.terrain.nearest(move["kind"], p["x"], p["z"])
                if not spot:
                    return {"error": f"I don't see any {move['kind']} in the explored part of the map."}
                stand = spot["y"] + 1
                tasks.append({"kind": "navigate", "x": spot["x"], "y": stand, "z": spot["z"], "how": "map",
                              "label": f"nearest {move['kind']}", "why": f"{spot['name'].replace('_', ' ')} at {spot['x']} {spot['z']}, "
                              f"{math.dist((p['x'], p['z']), (spot['x'], spot['z'])):.0f} blocks away"})
        return {"tasks": tasks}

    def shutdown(self) -> None:
        self.stop_agent(force=True)
        if self.world:
            self.world.stop()


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet: the page polls
            pass

        def _json(self, code: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 200_000:
                return {}
            try:
                return json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return {}

        def _file(self, path: Path | None, ctype: str) -> None:
            if path is None or not path.is_file():
                return self._json(404, {"error": "not found"})
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "max-age=86400")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?")[0]
            m = re.fullmatch(r"/tex/(item|hud)/([a-z0-9_]+)\.png", path) or re.fullmatch(r"/tex/(entity)/([a-z_]+(?:/[a-z_]+)?)\.png", path)
            if m:
                return self._file(texture(m.group(1), m.group(2)), "image/png")
            m = re.fullmatch(r"/fonts/([A-Za-z0-9_-]+\.woff2)", path)
            if m:
                return self._file(FONTS / m.group(1), "font/woff2")
            if path == "/":
                data = PAGE.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            elif path == "/api/state":
                self._json(200, app.state())
            elif path == "/api/observe":
                obs = app.observe()
                self._json(200 if obs else 503, obs or {"error": "no bot"})
            elif path == "/api/events":
                self._events()
            elif path == "/api/places":
                self._json(200, app.places())
            elif path == "/api/status":
                st = app.bot_status()
                self._json(200 if st else 503, st or {"error": "no status (no bot, or a bot without /status)"})
            elif path == "/api/column":
                q = dict(p.split("=", 1) for p in (self.path.split("?") + [""])[1].split("&") if "=" in p)
                try:
                    col = app.terrain.column(int(q["x"]), int(q["z"])) if app.terrain else None
                except (KeyError, ValueError):
                    return self._json(400, {"error": "x and z are needed"})
                self._json(200 if col else 404, col or {"error": "not explored"})
            else:
                self._json(404, {"error": "not found"})

        def _events(self):
            q: queue.Queue = queue.Queue()
            with app.lock:
                backlog = list(app.lines)
                app.subscribers.append(q)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            try:
                for row in backlog:
                    self.wfile.write(f"data: {json.dumps(row)}\n\n".encode())
                self.wfile.flush()
                while True:
                    try:
                        row = q.get(timeout=15)
                        self.wfile.write(f"data: {json.dumps(row)}\n\n".encode())
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except OSError:
                pass
            finally:
                with app.lock:
                    app.subscribers.remove(q)

        def do_POST(self):
            path, body = self.path.split("?")[0], self._body()
            if path == "/api/parse":
                text = str(body.get("text") or "").strip()[:300]
                if not text:
                    return self._json(400, {"error": "type something"})
                found = app.resolve(text)
                return self._json(400 if "error" in found else 200, found)
            if path == "/api/terrain":
                t = app.terrain
                if not t:
                    return self._json(200, {"chunks": [], "explored": False})
                app.save_world()
                try:
                    box = [int(body[k]) for k in ("cx0", "cz0", "cx1", "cz1")]
                    known = {str(k): float(v) for k, v in dict(body.get("known") or {}).items()}
                    return self._json(200, {"chunks": t.chunks(*box, known=known)})
                except (KeyError, TypeError, ValueError) as e:
                    return self._json(400, {"error": f"bad request: {e}"})
            if path == "/api/seedmap":   # the predicted map, for the parts the region files don't have yet
                sm = app.seedmap
                if not sm or not sm.available:
                    return self._json(200, {"chunks": [], "available": False})
                try:
                    box = [int(body[k]) for k in ("cx0", "cz0", "cx1", "cz1")]
                    if box[2] < box[0] or box[3] < box[1] or (box[2] - box[0] + 1) * (box[3] - box[1] + 1) > 64 * 64:
                        return self._json(400, {"error": "the box must be at most 64 x 64 chunks"})
                    have = {str(k) for k in body.get("have") or []}
                    return self._json(200, {"chunks": sm.chunks(*box, have=have), "available": True})
                except (KeyError, TypeError, ValueError) as e:
                    return self._json(400, {"error": f"bad request: {e}"})
                except (OSError, subprocess.SubprocessError) as e:
                    return self._json(500, {"error": f"the seed map program failed: {e}"})
            try:
                if path == "/api/world/start":
                    err = app.start_world(int(body.get("seed_index", 0)), bool(body.get("fresh")))
                elif path == "/api/world/stop":
                    err = app.stop_world()
                elif path == "/api/run":
                    err = app.run_task(str(body.get("item", "")), int(body.get("count", 1)),
                                       int(body.get("budget", 60)), str(body.get("config", "efficient")),
                                       str(body.get("text") or ""))
                elif path == "/api/stop":
                    err = app.stop_agent()
                elif path == "/api/navigate":
                    y = body.get("y")
                    err = app.navigate(int(body["x"]), None if y is None else int(y), int(body["z"]),
                                       str(body.get("label") or "")[:60], str(body.get("text") or ""))
                elif path == "/api/locate":
                    found = app.locate(str(body.get("kind", "")))
                    if isinstance(found, dict):
                        return self._json(200, found)
                    err = found
                elif path == "/api/reveal":
                    err = app.reveal(float(body["x"]), float(body["z"]), int(body.get("radius", 256)))
                elif path == "/api/reveal/cancel":
                    err = app.cancel_reveal()
                elif path == "/api/navigate/cancel":
                    err = app.cancel_nav()
                elif path == "/api/queue/remove":
                    err = app.unqueue(int(body["id"]))
                elif path == "/api/places":
                    err = app.edit_places(str(body.get("op", "")), str(body.get("name") or ""),
                                          int(body.get("x", 0)), int(body.get("y", 0)), int(body.get("z", 0)))
                    if not err:
                        return self._json(200, app.places())
                else:
                    return self._json(404, {"error": "not found"})
            except (TypeError, ValueError, IndexError, KeyError) as e:
                err = f"bad request: {e}"
            self._json(400 if err else 200, {"error": err} if err else app.state())

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8765, help="the page's port")
    ap.add_argument("--mc-port", type=int, default=25575, help="Minecraft server port for this world")
    ap.add_argument("--bridge-port", type=int, default=3055, help="bot bridge port for this world")
    args = ap.parse_args()
    app = App(args.mc_port, args.bridge_port)
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(app))
    httpd.daemon_threads = True
    print(f"CraftMind commands: http://127.0.0.1:{args.port}  (Ctrl+C stops everything it started)", flush=True)
    # A plain kill (SIGTERM) must also stop the world it started; otherwise its server and bot keep running unseen.
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        print("stopping...", flush=True)
        app.shutdown()
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
