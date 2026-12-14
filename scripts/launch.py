"""One command to turn CraftMind on: `./start.sh` (Linux, macOS) or `start.bat` (Windows) run this.

1. Checks Docker (the bot runs in a container; the world can't start without it).
2. Starts Ollama if it isn't already answering, and checks the model is there.
3. Starts the command page (ui/server.py) and opens it in the browser.

It doesn't start a world: do that from the page. Ctrl+C (or closing the terminal) stops the page, and with it the
world, bot and task it started; Ollama is stopped too, but only if this script started it. If the page is already
running, it just opens it. The page's output goes to the terminal and to logs/ui-dev/launch-<time>.log.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"


def say(msg: str) -> None:
    print(f"[start {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def env_value(key: str, default: str) -> str:
    """From the environment, else .env, else the default (like agent/config.py)."""
    if os.environ.get(key):
        return os.environ[key]
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith(f"{key}="):
                value = line.split("=", 1)[1].split("#", 1)[0].strip()
                if value:
                    return value
    return default


def get_json(url: str, timeout: float = 2):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.load(r)
    except Exception:
        return None


def wait(check, seconds: float, proc: subprocess.Popen | None = None) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return True
        if proc is not None and proc.poll() is not None:
            return False
        time.sleep(0.5)
    return False


def check_docker() -> None:
    if not shutil.which("docker"):
        say("WARNING: docker isn't installed: the page will open, but a world can't start")
        return
    if subprocess.run(["docker", "info"], capture_output=True, timeout=30).returncode:
        say("WARNING: Docker isn't running (start Docker / Docker Desktop): a world can't start until it is")


def start_ollama(url: str, model: str, log_dir: Path) -> subprocess.Popen | None:
    """Returns the Ollama process if this script started it, else None."""
    proc = None
    if get_json(f"{url}/api/tags") is None:
        exe = shutil.which("ollama")
        if not exe:
            say(f"WARNING: Ollama isn't answering at {url} and isn't installed: tasks that need the model will fail")
            return None
        say("starting Ollama")
        # Its own process group, so Ctrl+C in this terminal doesn't stop it before the page has stopped the agent.
        proc = subprocess.Popen([exe, "serve"], stdin=subprocess.DEVNULL, stdout=open(log_dir / "ollama.log", "a"),
                                stderr=subprocess.STDOUT, **new_group())
        if not wait(lambda: get_json(f"{url}/api/tags") is not None, 30, proc):
            say(f"WARNING: Ollama didn't come up (see {log_dir / 'ollama.log'})")
            return proc
    tags = get_json(f"{url}/api/tags") or {}
    names = {m.get("name") for m in tags.get("models", [])}
    if model not in names and f"{model}:latest" not in names:
        say(f"WARNING: the model {model} isn't in Ollama: run `ollama pull {model}`")
    else:
        say(f"Ollama ready ({model})")
    return proc


def new_group() -> dict:
    if WINDOWS:
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def stop(proc: subprocess.Popen, name: str, seconds: float) -> None:
    if proc.poll() is not None:
        return
    say(f"stopping {name}")
    if WINDOWS:
        proc.terminate()
    else:
        proc.send_signal(signal.SIGTERM)
    try:
        proc.wait(seconds)
    except subprocess.TimeoutExpired:
        say(f"{name} didn't stop in {seconds:.0f} s: killing it")
        proc.kill()
        proc.wait()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8765, help="the page's port")
    ap.add_argument("--no-browser", action="store_true", help="don't open the page in the browser")
    args = ap.parse_args()
    page = f"http://127.0.0.1:{args.port}"
    log_dir = ROOT / "logs" / "ui-dev"
    log_dir.mkdir(parents=True, exist_ok=True)

    if get_json(f"{page}/api/state") is not None:
        say(f"the page is already running: {page}")
        if not args.no_browser:
            webbrowser.open(page)
        return 0

    check_docker()
    ollama = start_ollama(env_value("LOCAL_MODEL_URL", "http://localhost:11434").rstrip("/"),
                          env_value("DEV_MODEL", "qwen3:4b-instruct"), log_dir)

    log_path = log_dir / f"launch-{time.strftime('%Y%m%d-%H%M%S')}.log"
    # On Linux/macOS the page gets its own session: only this script receives Ctrl+C or the terminal closing, and it
    # sends the page one SIGTERM, which stops the world it started (ui/server.py). Without that, closing the terminal
    # would send the page a SIGHUP, which kills it without stopping the server and the bot container.
    # On Windows Ctrl+C reaches the page directly and it stops itself.
    page_proc = subprocess.Popen([sys.executable, "-u", "-m", "ui.server", "--port", str(args.port)], cwd=ROOT,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, encoding="utf-8", errors="replace",
                                 **({} if WINDOWS else {"start_new_session": True}))

    def pump():
        with open(log_path, "w", encoding="utf-8") as log:
            for line in page_proc.stdout:
                log.write(line)
                log.flush()
                try:
                    sys.stdout.write(line)
                    sys.stdout.flush()
                except (OSError, ValueError):   # the terminal was closed: keep the log going
                    pass
    threading.Thread(target=pump, daemon=True).start()

    stopping = threading.Event()
    if not WINDOWS:
        def on_signal(*_):
            stopping.set()
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(sig, on_signal)

    code = 0
    try:
        if not wait(lambda: get_json(f"{page}/api/state") is not None, 30, page_proc):
            say(f"the page didn't start (see {log_path})")
            code = 1
        else:
            say(f"CraftMind is on: {page}  (Ctrl+C turns everything off)")
            if not args.no_browser:
                webbrowser.open(page)
            while page_proc.poll() is None and not stopping.is_set():
                time.sleep(0.5)
    except KeyboardInterrupt:   # Windows: the page got the Ctrl+C too and is stopping its world
        stopping.set()
    finally:
        if WINDOWS and stopping.is_set():
            try:
                page_proc.wait(90)
            except (subprocess.TimeoutExpired, KeyboardInterrupt):
                page_proc.kill()
        stop(page_proc, "the page (and its world)", 90)
        if ollama is not None:
            stop(ollama, "Ollama", 15)
        say("everything is off")
    return code


if __name__ == "__main__":
    sys.exit(main())
