# Testing the command page on Windows (hand-off, 2026-12-13)

This branch, `ui-command-center`, has the command page (`ui/`, CHANGELOG §43–50) and the bot's new `GET /status` and `moveToXZ` (from branch `bot-status`, §48). **None of it has run with a live world yet.** On the Linux laptop the experiment queue (§42) was running, so `bot/src` couldn't change there and the bot image couldn't be rebuilt. This Windows laptop has no queue, so everything can be tested here.

Read CHANGELOG §43–50 first: what each part does, what was tested without a world, and what is still unknown.

## Setup

1. Docker Desktop (running), Ollama with `qwen3:4b-instruct` (`ollama pull qwen3:4b-instruct`), Python 3.11+, Node.js 18+. Java 21 is found in the Minecraft launcher's folders by `scripts/play.py` (`%APPDATA%\.minecraft\runtime`, or `jre` for Feather Client; else set `JAVA_HOME`).
2. `server/server-1.21.1.jar` (not in git): copy it from the other laptop or download Mojang's 1.21.1 server jar.
3. `python -m venv .venv`, then `.venv\Scripts\pip install -r agent\requirements.txt`.
4. `cd bot`, `npm install`. The page serves Minecraft textures from `bot/node_modules/prismarine-viewer`; without it the sprites show as letters.
5. Build the bot image with the new bridge: `docker build -f sandbox/Dockerfile -t craftmind-sandbox .` (from the repo root).
5b. Optional, for the predicted map (§53): `.venv\Scripts\python scripts\build_seedmap.py` (needs gcc, cc or clang; MinGW's gcc works). Without it the page has no preview and works as before.
6. `.venv\Scripts\python -m pytest -q tests/test_ui.py` should pass (the whole suite passed on Linux: 136).

## Run

`.venv\Scripts\python -m ui.server`, then open http://127.0.0.1:8765. The world uses ports 25575 (Minecraft) and 3055 (bridge). On Windows the server listens on 127.0.0.1 (`scripts/play.py` `server_host()`), so the Watch panel should say `localhost:25575`.

## What to test, in order

1. **Start world** (seed picker, Fresh). The overlay should show the server's progress messages, then the live map. If it fails, read `logs/play/play-1.21.1-seed<seed>/server.log` and `bot.log`. On Linux the first try failed because the server listened on 127.0.0.1 and the container couldn't reach it (fixed for Linux with the docker0 address; Windows should be fine, as in §41, but check).
2. **Watch in Minecraft:** join the address from Minecraft Java 1.21.1 on this laptop.
3. **Map terrain:** it should fill in within about 20 s (the page asks the server to `save-all`, then reads `server/play-…/world/region`). Check the colours look like the in-game map, then the bot arrow, mobs (faces), tables and furnaces.
4. **Bot panel with `/status`:** armour, XP, the "Day N" time, and the arrow following the bot's real facing. Check the arrow's direction against the game (F3). The yaw conversion is in `ui/index.html` (`facingYaw`, mineflayer yaw 0 = north). Air only shows underwater.
5. **Click-to-walk:** click an explored block, then Navigate here. The walk card should show distance and moves, then Arrived. Also try a spot the bot can't reach (a lake's middle, a cliff top) and check it fails with a reason. Try Cancel walk (it takes effect after the current 20 s move).
6. **Home and waypoints:** Set as home, then type "return to base". Save a waypoint, then type "go to <its name>".
7. **Queue:** start "get 8 oak logs" (Efficient mode), then send "return to base" while it runs. It should be queued and start when the task ends.
8. **Structures:** "find a village" (or Layers, then Find the nearest). This checks the server's `locate` reply wording against the regex `LOCATED` in `ui/server.py`. The village is usually far, so the walk uses `moveToXZ`.
9. **Reveal terrain** (Layers): 256 × 256 first. Check the server's `forceload` replies match `added` / `refused` in `App._reveal`, and how long it takes.
10. **Stop task** (Windows ends the agent at once; there's no SIGTERM) and **Stop world**.

**First run: 2026-12-14, see CHANGELOG §52** (all ten pass after six fixes; the arrow against F3 in the game is still unchecked).

Put what you find and fix in CHANGELOG.md as a new section (the user wants every change documented with reasons and results).

## Rules that still hold

- Don't change the agent (`agent/`) or what `/observe` returns: the 40 reported experiment runs and the running queue on the other laptop depend on them.
- Use the rules-read commands above; the model is only needed for unusual wording and Full mode.
