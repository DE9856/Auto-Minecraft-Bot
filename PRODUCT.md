# CraftMind

## What it is

CraftMind is an autonomous Minecraft agent driven by a small local LLM (Ollama), built as a 3-person class project on agentic AI. It plans from the game's recipes, writes or picks programs for each plan step, runs them in a sandboxed Mineflayer bot, checks the result from the inventory, and retries or replans. The research side (experiments, ablations, report) lives in `eval/` and `docs/report/`.

## Surfaces

- **Command UI** (`ui/`): a local page where a person starts a world and tells the bot what to get in plain words ("go mine diamonds"). Each command becomes one "obtain N item" task that the person confirms before it runs. The page shows the agent's progress, the bot's vital signs, surroundings and inventory.

## Users and scene

The project's own team and the people they demo it to (classmates, instructors), on a laptop at a desk, often with Minecraft open next to the page to watch the bot. Sessions run from minutes to over an hour; the page is glanced at while the bot works.

## Product truth to preserve

- The agent only does "obtain N item" tasks; the UI never implies it can do anything else.
- Commands are confirmed before they run (count, item, budget, mode).
- Everything shown comes from the real backend: agent output, the bot's observation (`/observe`), world state. No invented progress, no fake world view.
- Item art is Minecraft's own textures, served locally from the bot's `prismarine-viewer` dependency.
- Local only: the page listens on 127.0.0.1 and talks to nothing outside the machine.

## Platform

web (desktop first, works on tablet and phone widths).

## Stack

Plain static HTML/CSS/JS in one file (`ui/index.html`), served by a stdlib Python server (`ui/server.py`). No build step, no framework. Fonts self-hosted in `ui/fonts` (Geist, IBM Plex Mono; OFL).

## Assumptions (inferred from the user's redesign brief, 2026-12-13; not separately confirmed)

- Audience and scene above.
- Desktop is the main use; mobile is for checking on a running task.
