# Changelog

Everything built and changed in CraftMind so far, in the order it happened, with the reasons.
Work happened on 2026-11-18 (Week 1, Day 1, §1–14) and 2026-11-23 (the reactive body, §15).

- **Status:** the bot, bridge, sandbox and Python agent all work end to end with a local model. The experiment runner, metrics and charts (`eval/`, Owner C) are not built yet.
- **2026-11-30, attempt sinks fixed:** from the analysis of the `full` rerun (§19): climbing out of mines to search for surface things, a Mineflayer bug that made the bot think it was drowning, no more dropping into flooded caves, carrying the crafting table, hunting any animal on the way, and leaving Endermen alone. All tested live; the `full` rerun to measure them is next ([§20](#20-2026-11-30-fixing-where-the-attempts-went)).
- **2026-11-30, survival fixes tested live:** all 7 checks from §18 pass in the game. Testing found 3 body bugs, all fixed: hunting could never fire, and fleeing or digging in at low health got the bot killed by a single zombie twice ([§19](#19-2026-11-30-live-tests-of-the-survival-fixes)).
- **2026-11-23, survival fixes:** the first `full` experiment showed the bot dying to mobs because it never heals. Seven fixes were made ([§18](#18-2026-11-23-first-full-experiment-and-survival-fixes)).
- **2026-11-23, clean run:** iron pickaxe in a fresh world from an empty inventory, in one go: **22 attempts, 5.4 minutes**, no help ([§15](#15-2026-11-23-the-reactive-body)).
- **2026-11-23:** the bot now has an always-on **body** that fights, flees, eats, swims and digs itself free **during** programs as well as between them, and stops a program in an emergency. Programs are short (20 s), and the agent sees a history of recent programs. With this, cooked beef and cooked porkchops (hunting, never tried before) both succeeded on the first run ([§15](#15-2026-11-23-the-reactive-body)).
- **Headline result:** in a fresh world, with player-like perception (no x-ray) and no server help, the agent obtained an iron pickaxe. It took about 12 runs with code fixes in between, not one uninterrupted run ([§9](#9-test-runs-and-results)).

## Contents

1. [Day 1 decisions](#1-day-1-decisions)
2. [Minecraft server](#2-minecraft-server)
3. [Bot ↔ agent interface contract](#3-bot--agent-interface-contract)
4. [Bot and bridge (Node.js)](#4-bot-and-bridge-nodejs)
5. [Docker sandbox](#5-docker-sandbox)
6. [Python agent](#6-python-agent)
7. [Player-like perception (no x-ray)](#7-player-like-perception-no-x-ray)
8. [Survival and player-like behaviour](#8-survival-and-player-like-behaviour)
9. [Test runs and results](#9-test-runs-and-results)
10. [Bugs found and fixed](#10-bugs-found-and-fixed)
11. [Known limitations](#11-known-limitations)
12. [Not done yet](#12-not-done-yet)
13. [How to run everything](#13-how-to-run-everything)
14. [File map](#14-file-map)
15. [2026-11-23: the reactive body](#15-2026-11-23-the-reactive-body)
16. [2026-11-23: the experiment runner](#16-2026-11-23-the-experiment-runner)
17. [2026-11-23: metrics and charts](#17-2026-11-23-metrics-and-charts)
18. [2026-11-23: first full experiment, and survival fixes](#18-2026-11-23-first-full-experiment-and-survival-fixes)
19. [2026-11-30: live tests of the survival fixes](#19-2026-11-30-live-tests-of-the-survival-fixes)
20. [2026-11-30: fixing where the attempts went](#20-2026-11-30-fixing-where-the-attempts-went)

---

## 1. Day 1 decisions

These are locked after Week 1 (README rules). They live in `configs/game.yaml` and `docs/interface.md`.

| Setting | Value | Why |
|---|---|---|
| Minecraft version | **1.21.1** | The team chose 1.21. Mineflayer 4.39 is tested on 1.21.1 but not on plain 1.21; both use the same network protocol (767). |
| Difficulty | easy | Team decision |
| Game mode | survival | |
| Online mode | false | Bots need offline mode |
| World seeds | `12345, 67890, 24680` | Chosen by Claude because none were given; change them now if needed |
| Program timeout | 60 s | Team decision |
| Max attempts per step | 4 | Team decision (`max_retries_per_task`) |
| Observation range | 16 blocks, for both blocks and entities | Team decision |
| Bot death | Counts as a task failure | Team decision |
| World reset | Per experiment: `reset_world: per_run` (default) or `per_task` | Team decision |
| LLM | **`qwen3:4b-instruct` via Ollama (local)** | Team decision; see the model comparison below |
| Planner | `planner: llm` (default) or `recipe` | Team decision: an LLM planner backed by the recipe planner |

### Model comparison

Each model was given the same task, a wooden pickaxe, on a laptop with an RTX 3050 (4 GB GPU) and 14 GB RAM.

| Model | Speed | Result |
|---|---|---|
| `qwen3:4b-instruct` | ~25 tokens/s, 6–12 s per program | Usable **once the prompt has worked examples**. Chosen. |
| `qwen3:4b` (thinking) | Thought for ~5 minutes per answer | Unusable: the "don't think" setting is ignored |
| `qwen2.5:7b` | ~8 tokens/s | Too slow (doesn't fit in 4 GB of GPU memory) and invented APIs |

---

## 2. Minecraft server

- **Server jar:** the official 1.21.1 server was downloaded from Mojang to `server/server-1.21.1.jar` and checked against Mojang's SHA-1. It's git-ignored.
- **`scripts/start_server.sh [seed_index]`:**
  - Reads `configs/game.yaml` and writes `server.properties` on every start, so nobody can drift from the pinned settings.
  - Each seed gets its own world folder: `server/world-seed<seed>/`.
  - The port comes from `MC_PORT` in `.env`.
  - Writes `eula=true`: running the server means accepting Mojang's EULA.
- **`.gitignore`:** now also covers the generated server files (`eula.txt`, `server.properties`, `server/*.json`).
- **Worlds on disk:** `world-seed12345` (heavily used for testing; delete before experiments), `world-seed67890`, `world-seed24680`.

---

## 3. Bot ↔ agent interface contract

`docs/interface.md` is the frozen contract (v1) between the bot (Owner A) and the agent (Owners B and C).

- **Transport:** HTTP + JSON on `127.0.0.1:$BOT_BRIDGE_PORT` (default 3000), with three routes:
  - `GET /health`
  - `GET /observe`: returns the **Observation**
  - `POST /execute`: takes an **Action**, returns a **Result**
  - One program at a time; a second request gets `409`.
- **Observation:**
  - Position, dimension, biome, health, food, time of day, `is_night`.
  - Inventory as `{item: count}` and the held item.
  - `nearby_blocks`: count and nearest position per block type, **seen blocks only**.
  - `nearby_entities`: **visible mobs only**.
  - `known_places`: remembered crafting tables and furnaces at any distance.
  - All names are Minecraft IDs without the `minecraft:` prefix.
- **Action:** `{task, code, timeout_ms}`. `code` is the body of an async function. Only these names are in scope: `bot`, `mcData`, `Vec3`, `log` and the primitives.
- **Result:** `success`, `timed_out`, `error {type, message, line, stack}`, `events`, `inventory_delta`, and a fresh `observation`.
  - `success` only means the code didn't crash. Task success is decided by the verifier, from the inventory.
- **Error types:** `PrimitiveError | SyntaxError | RuntimeError | Timeout | Death | Disconnected`.
- **Event types:** `log | chat | damage | death | respawn | kicked | reflex`.
- **Sample data in `tests/fixtures/`:** all real captures from the game.
  - `observation_spawn.json`, `observation_night_mobs.json`
  - `result_success.json`, `result_error.json`, `result_timeout.json`, `result_death.json`
  - `action_mine_logs.json`

---

## 4. Bot and bridge (Node.js)

The dependencies are pinned exactly in `bot/package.json`:
- `mineflayer 4.39.0`
- `mineflayer-pathfinder 2.4.5`
- `prismarine-viewer 1.33.0`: a dev dependency only, which keeps the sandbox image smaller

### Files

| File | What it does |
|---|---|
| `bot/src/index.js` | Connects the bot and runs the HTTP bridge. Reads `.env` and `configs/game.yaml`. Listens on 127.0.0.1 only. Records events that happen between programs. Starts perception and reflexes. Saves and loads perception memory. |
| `bot/src/observe.js` | Builds the Observation from perception (seen blocks, visible mobs, known places). |
| `bot/src/execute.js` | Runs generated code in a `node:vm` context limited to the allowed names. Handles the timeout, death and disconnects, plus the event log and the inventory change. |
| `bot/src/perception.js` | What the bot can know, like a player ([§7](#7-player-like-perception-no-x-ray)). |
| `bot/src/reflexes.js` | Survival reflexes while idle ([§8](#8-survival-and-player-like-behaviour)). **Replaced by `bot/src/body.js` on 2026-11-23 ([§15](#15-2026-11-23-the-reactive-body)).** |
| `bot/src/primitives/index.js` | The 9 primitives generated code calls. |
| `bot/src/primitives/README.md` | Arguments, defaults and return values for each primitive. |
| `bot/src/hello.js` | Smoke test: joins the server and says hello. |

### Primitives

| Primitive | Notes |
|---|---|
| `mineBlock(name, count)` | Picks the best tool, checks the tool needed, collects drops (waits for them to land), prefers blocks at the bot's own level |
| `craftItem(name, count)` | One batch per craft (1.21.1 workaround) and waits for the server to confirm. Uses a nearby, remembered or newly made crafting table. The error lists exactly what's missing. |
| `smeltItem(input, fuel, count)` | Uses a nearby or remembered furnace, or builds a new one on the spot from cobblestone |
| `placeItem(name, position?)` | Without a position it picks a spot itself, digging out room in tight spaces. Never places against usable blocks unless it must, and then sneaks. |
| `moveTo(x, y, z, range)` | Pathfinder |
| `equip(name, destination)` | |
| `killMob(name, maxSeconds)` | Best weapon, chases the mob, collects drops |
| `eat(name)` | Refuses non-food, and refuses when food is already full |
| `exploreUntil(direction, maxSeconds, checkFn)` | `north/south/east/west/{x,z}` walk the surface. `down` digs to y=16 and strip-mines. Checks `checkFn` every 10 ticks, grabs useful ores it passes, returns `null` when stuck. |

Every primitive throws a `PrimitiveError` with a message written for the LLM. For example: "Did you mean: oak_log…", "One recipe needs: 8 cobblestone (have 7)", "iron_ore is underground: dig down…".

### Pathfinder settings

- **Planning time:** 20 seconds instead of the default 5, so long routes through rock can be planned.
- **Blocks it may build with:** dirt, netherrack and junk stone (andesite, diorite, granite, tuff, cobbled deepslate) always. Cobblestone only above a reserve of 16, so it never eats furnace or tool materials.

---

## 5. Docker sandbox

`sandbox/Dockerfile`, `scripts/start_bot.sh`, `.dockerignore`.

- **Base image:** `node:22.23.1-bookworm-slim`, pinned by digest. It installs with `npm ci` from the lockfile and runs as the unprivileged `node` user. The image is 921 MB.
- **Run flags:**
  - `--read-only` with a `noexec` tmpfs on `/tmp`
  - `--cap-drop ALL`, `no-new-privileges`
  - 1 GB RAM, 2 CPUs, 256 processes
  - The bridge is published on `127.0.0.1` only
- **Mounts:** `configs/game.yaml` and `skills/library/` are read-only. `logs/bot_state/` is read-write, for perception memory. All use the `:z` SELinux label.
- **Server access:** the bot reaches the Minecraft server through `host.docker.internal`; no firewall changes were needed on Fedora.
- **Tested by escaping the `vm` on purpose**, then probing what the escaped code could reach:
  - It ran as uid 1000 with no capabilities.
  - Writing to the bot code or the skill library was blocked (EROFS).
  - Running files from `/tmp` was blocked (EACCES).
  - Your home folder, `.env` and the API key were not visible.
  - The memory and process limits were active.
- **Not isolated:** network access ([§11](#11-known-limitations)).
- **Use `./scripts/start_bot.sh --build` after any change to `bot/src`.**

---

## 6. Python agent

Python 3.14 in `.venv`. The pinned dependencies are PyYAML 6.0.3 and pytest 9.2.0; HTTP uses only the standard library.

### Loop (`agent/main.py`)

`observe → curriculum picks a task → plan → for each step: write code → check → run → verify → save skill → (replan on failure) → verify the task from the inventory`

### Modules

| Module | Role |
|---|---|
| `agent/config.py` | Loads `.env`, `configs/game.yaml` and an experiment config. Expands `${ENV}`. Validates `planner`. |
| `agent/bridge.py` | Bridge client. The HTTP timeout is `timeout_ms + 15 s`, which catches a frozen bridge. Raises `BridgeError`, which stops the run. |
| `agent/llm/client.py` | Ollama client with `think: false`, temperature 0.2, seed = world seed, and `keep_alive` 30 min. Logs every call with tokens and timing. |
| `agent/mcdata.py` | Game facts from minecraft-data: recipes, block drops, harvest tools, foods, mobs. Adds a hand-made smelting table and fuel values. Also provides the step facts for the code writer and the list of usable stations. |
| `agent/planner/steps.py` | The `Step` type (`mine/craft/smelt/place/kill`), plus whether each step came from the plan or a repair |
| `agent/planner/recipe.py` | **Recipe planner:** builds a plan from real recipes, handling tool tiers, table and furnace placement, fuel and leftover materials. Also has the plan checker, `fill_counts` (counts worked out backwards from the goal), `repair` and consolidation (merging repeated steps). |
| `agent/planner/planner.py` | **LLM planner:** the model writes the steps and their order, given recipe facts. Code fills in the counts, and the recipe planner inserts missing steps. Falls back to the recipe planner, logged, if the repair fails. |
| `agent/codegen/prompts.py` | System prompt: the exact API, rules, the mistakes this model actually makes, and 4 worked examples (stone pickaxe, placing, trees, iron). Each step's prompt adds recipe and location facts. |
| `agent/codegen/checks.py` | Checks before running: forbidden names, invented APIs, unknown item names (with suggestions), wrong arguments, uncalled or unawaited functions, wrong explore direction, crafting smelted items, and `node --check` syntax with the line number. |
| `agent/codegen/codegen.py` | Self-correction loop: up to 4 attempts per step, keeping the conversation short for a small model |
| `agent/verifier/verifier.py` | Inventory-based checks. Death always fails. A step that falls short still passes if the rest of the plan can run. |
| `agent/skills/library.py` | Verified skills saved as `skills/library/<name>.js` plus `index.json`. One skill per step type, keeping the newest working code. Retrieval by action, item and word overlap. |
| `agent/curriculum/curriculum.py` | LLM curriculum guided by a tech tree (wood → stone → iron → diamond), with validation and a fallback. The ablation picks randomly. Gives up on a task after 2 failures. |
| `agent/logger.py` | Writes `logs/<run_id>/`: `run.json`, `llm.jsonl`, `attempts/NNNN.json`, `attempts.jsonl`, `tasks.jsonl`, `summary.json` |

### Experiment configs (`configs/experiments/*.yaml`)

- **Filled in:** `seeds`, `reset_world: per_run` and `planner: llm` in all six configs.
- **Switches:**
  - `full`: everything on.
  - `baseline`: everything off.
  - Each `no_*`: that one feature off.
- **Still TODO:** `attempt_budget` in all six, and the switches in `extension.yaml`.

### Tests

**30 unit tests**, no game needed: `.venv/bin/python -m pytest tests`.
- **Planner:** valid plans for 8 goals, the right wood type, using the inventory, smelting instead of crafting from nuggets, `fill_counts`, repair, inventory allocation order.
- **Checks:** every check listed above.
- **Verifier and skill library.**

---

## 7. Player-like perception (no x-ray)

**Problem (found by the user):** the server sends full chunk data, including ore buried in stone, the same as it does to a normal game client. The bot was using it directly, which is x-ray. From one spot, the raw data had **22 iron ore and 63 coal ore** within 16 blocks, all buried.

**Change (`bot/src/perception.js`):**
- **Sight:** a block is known only once it has been **seen**: exposed to air, and with a clear line of sight from the bot's eyes to that face (raycast).
- **Memory:** seen blocks are remembered and updated as blocks change.
- **Scan:** every 10 ticks, 24-block radius, about 40–60 ms.
- **Everything uses it:** the observation, `findBlock`/`findBlocks` in primitives and in generated code, and mobs (hidden behind walls).
- **Limits on generated code:**
  - `bot.blockAt` only answers for remembered blocks or within reach (4.5 blocks).
  - `bot.world` (raw chunk data) is blocked, both in the bot and in the pre-run checks.
- **Memory survives restarts within one world.** It's saved to `logs/bot_state/memory-<world>.json` when the bot stops and every minute, and never loaded into a different world.
- **Result:** from the same spot as before, the bot knows **0** of the buried ores.

---

## 8. Survival and player-like behaviour

Changes made as fair test runs ran into real-player problems:

- **Finding things:**
  - Surface things (trees, sand, animals): walk with `exploreUntil('north'…)`.
  - Underground things (ores, buried stone): `exploreUntil('down')`.
  - This is taught in the prompt, in each step's facts, in primitive error messages, and enforced by pre-run checks in both directions.
- **Strip-mining:** `exploreUntil('down')` digs to y=16, then tunnels sideways. It checks for the target continuously and mines useful ores it sees in the walls.
- **Reflexes while idle** (`bot/src/reflexes.js`):
  - Fights visible hostile mobs within reach with its best weapon.
  - Runs from mobs when health ≤ 6, and always from creepers.
  - Swims up in water.
  - Reports only changes of state, as `reflex` events.
- **Going back to base:** `craftItem` and `smeltItem` use remembered stations up to 256 blocks away, and `known_places` appears in the observation.
- **Setting up on the spot:** if the known station is more than 24 blocks away or can't be reached, the bot crafts and places a new crafting table (from planks or logs) or furnace (from 8 cobblestone) where it is.
- **Placing in tight spaces:** `placeItem` digs a spot out of the wall. It never opens a wall with water or lava behind it, and never mines ore to make room.
- **Climbing out of pits:** the pathfinder can build with spare cobblestone; `mineBlock` avoids digging straight down.
- **Replanning:** when a step fails, for example because a tool broke, the agent makes a new plan from the current state, up to 2 times per task. Not after a death.
- **Deaths between programs** (while the LLM is thinking) are reported at the start of the next Result and fail that task.

---

## 9. Test runs and results

All runs are in `logs/` (git-ignored).

### Engine tests against the real server

- **Primitive and bridge tests:** 28 passed, covering name restrictions, syntax and runtime errors with line numbers, misspelling hints, mining, the full wooden crafting chain, a furnace, smelting, eating, killing a cow, exploring, the timeout (movement really stops), blocking loops, the 409 lock, death, bad requests and stored skills.

### Agent runs with x-ray (before §7) — not fair

| Run | Result |
|---|---|
| Wooden pickaxe, single task | Success, 4 attempts, 63 s |
| Curriculum, 6 tasks (seed 12345) | 5/6 tasks, 10/40 attempts |
| Iron pickaxe, continuing from the curriculum run | Success, 9 attempts, about 4 min |

The world near spawn also had a crafting table left over from testing.

### Fair runs: no x-ray, no commands, fresh worlds

| World | Furthest point | What stopped it, and the fix |
|---|---|---|
| seed 67890 (jungle) | 8/14 steps | Placing against its own crafting table → `placeItem` picks its own spot and sneaks |
| seed 24680 (plains, no trees in sight) | 0 steps | Dug down to look for trees → surface vs underground teaching |
| seed 24680 | 7/14 | Wrong furnace recipe ("8 planks") → recipe facts for every step |
| seed 24680 | — | Killed by zombies 5 times while idle at night → reflexes |
| seed 24680 | 10/14 | Walked 600 blocks across the surface looking for iron, then drowned → strip-mining, swim reflex |
| seed 24680 | 8/14 | Trapped in a 9-block pit it dug → cobblestone above the reserve for climbing, avoid pits |
| seed 24680 | **found and mined iron** | Furnace 50 blocks up → walk to remembered stations, `known_places` |
| seed 24680 | — | Couldn't plan the route back (5 s limit) → 20 s planning time |
| seed 24680 | iron found again | Stone pickaxe broke → replanning |
| seed 24680 | — | Climbing 43 blocks up a shaft (placing and breaking) → set up stations on the spot, dig out room to place |
| seed 24680 | — | Walked past iron while looking for coal → continuous checks, grab ores passed |
| seed 24680 | — | Planner double-counted sticks → inventory goes to the earliest step, recipe fallback, fuel names |
| seed 24680 | **SUCCESS: iron pickaxe** | Built a furnace on the spot, smelted 3 iron with planks, crafted the pickaxe (2 attempts, 68 s) |

**Help the fair runs got, recorded honestly:**
- **A test walk:** one test program walked the bot back to its furnace. A skeleton killed the bot right afterwards and it lost everything, so this gave no lasting advantage.
- **Restored memory:** the bot's memory of its stations was rebuilt once, from its own logged observations, after a restart had wiped it.
- **Skills:** learned in earlier fair runs and kept across runs. The 13 skills learned with x-ray were moved out of the library before the fair runs.
- **Another player:** the user was in the world for part of the time.

---

## 10. Bugs found and fixed

| Bug | Fix |
|---|---|
| Biome was always `null` on 1.21.1 | Look up the biome name from the registry by ID |
| `bot.craft(recipe, n > 1)` makes only 1 batch on 1.21.1 | Craft one batch at a time |
| Back-to-back crafts fell out of step with the server | Wait until the inventory confirms each craft |
| Mined drops that fell or were still in flight were missed | Wait for drops to land; several pickup passes |
| `timed_out` was `false` for blocking-loop timeouts | Keep the abort reason |
| Deaths while idle were invisible to the agent | Report them in the next Result; they fail the task |
| Pathfinder used up furnace cobblestone as building blocks | Cobblestone only above a reserve of 16 |
| A failed craft gave a confusing "ran out of materials" | Says what one batch needs and what the bot has |
| Placing against a crafting table opens it instead of placing | Avoid usable blocks; sneak when there's no other option |
| `exploreUntil` threw when stuck, killing loops over directions | Returns `null` and logs it |
| LLM plans had wrong counts (0/6 valid) | Code fills in the counts; the recipe planner repairs missing steps (6/6 valid) |
| The plan checker assumed oak wood | Uses the local wood type |
| "Working backwards" dropped tool steps | Tools count as needed by mining steps |
| LLM mine steps used the wrong item (planks from a log block) | A mine step's item is the block's real drop |
| Inventory given to the last consumer instead of the first | Allocation follows the order the plan runs in |
| Vague fuel ("planks") became coal | Map to the bot's own wood; prefer a fuel it already has |
| The verifier failed short steps even when the plan could continue | Pass if the rest of the plan can run |
| Restarting the bot wiped its memory | Save and load per world |
| Pathfinder gave up on long routes after 5 s | 20 s planning time |
| The test harness's `pkill` killed its own shell | Kill by PID |

---

## 11. Known limitations

- **The pathfinder knows the real terrain.** Finding things is limited to what was seen, but walking routes use the true world, unseen caves included.
- **No isolation on the network.** Code that escapes the `vm` could make outgoing connections, including to Ollama on this laptop. That's acceptable for a single-laptop project.
- **`logs/bot_state/` is writable from the sandbox.** Escaped code could tamper with the bot's memory, but nothing else.
- **A blocking loop after an `await` freezes the bridge.** The agent's HTTP timeout detects it; the bot then has to be restarted.
- ~~**Reflexes act only between programs.**~~ Fixed on 2026-11-23: the body acts during programs too ([§15](#15-2026-11-23-the-reactive-body)).
- **Tools wear out fast while strip-mining** (a stone pickaxe lasts 131 blocks). Replanning recovers, but slowly, and the planner doesn't make spare tools.
- ~~**The 60-second program limit is tight for exploring.**~~ Changed on 2026-11-23: programs are now 20 s on purpose, and search legs that make progress don't use up a step's attempts ([§15](#15-2026-11-23-the-reactive-body)).
- **The 4B model still makes many mistakes:** wrong recipes, over-applying examples, invented APIs. The checks, facts and replanning catch most of them.
- ~~**The bot ignores hunger.**~~ The body eats since 2026-11-23 (§15), keeps food up so it heals and hunts when it has no food (§18, not yet tested in the game).
- **The `PartialReadError` printed when the bot joins is harmless:** one recipe-book packet fails to decode on 1.21.1.

---

## 12. Not done yet

- ~~**A clean fresh-world run** of the iron pickaxe.~~ Done on 2026-11-23: 22 attempts, 324 s ([§15](#15-2026-11-23-the-reactive-body)).
- ~~**The experiment runner.**~~ Done on 2026-11-23 ([§16](#16-2026-11-23-the-experiment-runner)). The team still has to pick `attempt_budget`.
- ~~**Metrics and charts.**~~ Done on 2026-11-23 ([§17](#17-2026-11-23-metrics-and-charts)).
- **`attempt_budget`** in the experiment configs. At about 10 s per attempt on this laptop, 150–200 attempts would take about 30–40 minutes per run.
- **`docs/plan.md`** (the 4-week plan) is still a placeholder.
- **Before real experiments:**
  - Delete the test worlds (`server/world-seed*`).
  - Clear `skills/library/` (the 15 skills from the dev runs).
  - Clear `logs/bot_state/`.

---

## 13. How to run everything

```bash
# terminal 1: Minecraft server (seed index 0, 1 or 2)
./scripts/start_server.sh 0

# terminal 2: bot + bridge in the sandbox (add --build after changing bot/src)
./scripts/start_bot.sh
curl localhost:3000/health            # {"ok":true,"connected":true,...}

# terminal 3: local model (as your user, so it uses ~/.ollama/models)
ollama serve

# terminal 4: the agent
source .venv/bin/activate
python -u -m agent.main --task "1 iron_pickaxe" --budget 100                      # one task
python -u -m agent.main --config configs/experiments/full.yaml --budget 40        # curriculum
python -m pytest tests                                                            # unit tests
```

Each run's logs are in `logs/<run_id>/`. The summary is in `summary.json`, and every attempt is in `attempts/`.

---

## 14. File map

```
CHANGELOG.md                  this file
README.md                     setup and run instructions
.env / .env.example           ports, model names, Ollama URL (.env is git-ignored)
.dockerignore                 build context = bot/ only
configs/game.yaml             Day 1 settings (frozen after Week 1)
configs/experiments/*.yaml    one config per experiment
docs/interface.md             bot <-> agent contract (v1)
docs/setup_fedora.md          Fedora notes, sandbox, Ollama
scripts/start_server.sh       Minecraft server from game.yaml
scripts/start_bot.sh          bot in the Docker sandbox
sandbox/Dockerfile            sandbox image
server/                       server jar + worlds (git-ignored)
bot/src/                      index, observe, execute, perception, body, primitives/, hello
agent/                        config, bridge, mcdata, logger, main, llm/, planner/, codegen/, verifier/, skills/, curriculum/
skills/library/               verified skills (*.js + index.json)
tests/                        30 unit tests + fixtures/ (real captures)
logs/                         run logs + bot_state/ (git-ignored)
```

---

## 15. 2026-11-23: the reactive body

**The problem:** the bot felt dumb and slow to react. The loop was: the LLM thinks (~10 s), writes a program, the program runs **blind** for up to 60 s, then the LLM finds out what happened. Reflexes were off while a program ran, so a zombie, low health, drowning or an ore it walked past went unnoticed until the program ended. Between programs the bot stood still.

**The fix, in five parts:**

| # | Change | Where |
|---|---|---|
| 1 | **Reflexes run during programs too.** Fighting, fleeing, eating, swimming and digging free take over from the program; its walking and digging pause, and the primitives retry the action afterwards. | `bot/src/body.js`, `bot/src/primitives/index.js` (`yielding`, `digBlock`) |
| 2 | **Emergencies interrupt the program.** In lava, air below 8/20, a creeper within 5 blocks, health 6 or less with a mob close, 3+ mobs close, or a fight lasting over 15 s: the program stops right away with `error.type: "Interrupted"`. The agent re-runs the same code without asking the LLM (up to 2 times per step), after the body has dealt with it. | `body.js`, `bot/src/execute.js`, `agent/codegen/codegen.py` |
| 3 | **A "body" layer** that acts like a player on autopilot: fights or flees, eats the best food when hungry, swims to dry land when low on air, digs out of gravel that fell on it, hides in a covered 3-deep hole at night when hurt or outnumbered, picks up drops and mines ore within reach while the LLM thinks, and reports world events (night/day, a tool broke, inventory full). | `body.js` |
| 4 | **Short, steerable programs.** 20 s by default (`program_seconds` in each experiment config; the game's 60 s is the maximum), with more for smelting (15 + 11 s per item) and mining several blocks. `exploreUntil` stops 3 s before the time limit so the program can still finish. The prompt asks for one piece of work per program, e.g. one search direction. | `agent/config.py`, `codegen.py`, `prompts.py`, primitives |
| 5 | **The model sees what happened.** A history of the last 6 programs (what each did, how it ended, body events, where the bot ended up) goes into every prompt. A failed program that still moved the bot 12+ blocks counts as a **search leg**: it uses the budget but not one of the step's 4 attempts (up to 6 per step). | `codegen.py` (`summarize`, `searched`) |

**Interface contract v2** (`docs/interface.md`): new error type `Interrupted`, new event types `interrupt` and `world`, reflexes during programs, and the agent's shorter `timeout_ms`. `schema_version` is now 2. The shapes didn't change, so the v1 fixtures still parse.

**Also fixed while testing:**
- **Mobs treated as blocks:** the 4B model wrote `mcData.blocksByName.cow` (no such block) and crashed. A static check now catches it and points to `bot.nearestEntity`. The prompt has a hunting example, and kill steps get facts ("cow is a MOB, not a block").
- **Eating twice:** the server's food update arrives after `consume()` returns, so the body ate again. It now waits for the update and has a 3 s cooldown.
- **Surface check:** Mineflayer doesn't fill in sky light on 1.21.1, so "is the bot under open sky?" now scans the blocks above it.
- **Swimming:** holding jump doesn't get the bot out of deep or covered water, and `isInWater` misses some water (it stayed `false` while the bot drowned). The body now swims to the nearest dry land when air drops below 14/20, whatever `isInWater` says.

**Tests:** `tests/test_reactive.py` (8 new; 38 in total, all pass): reruns after interruption and their cap, time limits per step, history in the prompt, search legs, the budget inside a step, and the mob-as-block check.

**Live checks in the seed 24680 dev world** (server commands fed to the console, `/execute` with small test programs):

| Check | Result |
|---|---|
| A zombie walks up while idle | Fought it (and a skeleton), then picked up the bones and arrows |
| A zombie arrives during a 15 s walk | "fought skeleton (the program waits)" twice; the walk carried on afterwards |
| A creeper next to the bot during a program | Interrupted after 0.1 s; ran away |
| Hungry during a program | Ate bread mid-walk (food 12 → 17) |
| Items dropped nearby while idle | Picked them up |
| Night, health 9, on the surface | Dug a 3-deep hole and covered it; the next morning's program walked out by itself |
| Covered 7-deep pool, one way out | Swam out through the corner, idle and mid-program |
| Gravel placed on its head | Dug itself free |

**Agent runs with the LLM** (qwen3:4b-instruct, same world):

| Task | Result |
|---|---|
| 1 cooked_beef | First run: failed (cow searched as a block). After the fix: **success**, 9 attempts, 113 s. That run also showed the drowning problem, since fixed. |
| 2 cooked_porkchop | First run: failed (drowned in a lake 4 times; the swim trigger didn't fire). After the fix: **success**, 10 attempts, 234 s. It swam out of the lake, searched for pigs over 9 legs, and smelted on the first try. |

**Mistake during testing:** one test teleported the bot into solid rock (a wrong height in the test script). It suffocated and lost its inventory, including the iron pickaxe from §9. The key items were given back with `/give`. This only affects the dev world, which is deleted before real experiments anyway.

### Clean fresh-world iron pickaxe run (2026-11-23)

**Success in one go:** iron pickaxe from an empty inventory in a brand-new world, with no code changes, server help or human input during the run. Run `logs/20261123-190413_full_seed12345`.

- **Setup:** seed 12345, a freshly generated world (the old one was moved to `backups/dev-20261123/`), an empty skill library (the 19 dev skills were moved to `backups/dev-20261123/skills/`), no bot memory. Config `full.yaml`, qwen3:4b-instruct, budget 150.
- **Result:** **22 attempts, 324 s (5.4 min)**, 24 LLM calls (98 s of LLM time). It started in a dark forest at y 131.
- **What went wrong along the way, and how it recovered by itself:**
  - Mining 11 stone hit the 60 s limit once; the next program finished it (progress carried over).
  - The first dig for iron found none within its 15 s; the second program kept digging from there and found 3.
  - **Fuel ran short:** the plan crafted 16 dark oak planks but used 15 of them for the table, sticks and pickaxes, leaving 1, and smelting 3 iron needs 2. Four attempts failed on it; then the replanner added "mine 1 oak_log → craft 4 oak_planks" and smelting worked.
  - While the LLM was thinking, the body **mined 3 more iron ore it saw within reach**, and once swam up when low on air (12/20).
- **Compared with 2026-11-18:** the same goal took about 12 runs with code fixes in between ([§9](#9-test-runs-and-results)).

**Planner problems this run showed (fixed the same day):**
1. **Fuel ran short.** The plan's arithmetic was right (16 planks for 13 uses). But `craftItem` builds a **new** crafting table when the known one is over 24 blocks away, and it did that twice: for the stone pickaxe (4 planks) and deep down for the furnace (1 log). The planner didn't know.
   - **Planner:** `reserve_spare_tables` (`agent/planner/recipe.py`) adds wood for up to 2 spare tables when table recipes come after going underground: the first log and planks steps grow by 1 log / 4 planks each. The iron pickaxe plan in a dark forest is now 6 logs → 24 planks (was 4 → 16). Unused spare planks burn as fuel. Both planners (llm and recipe) do it.
   - **`smeltItem`:** uses fuel like a player: the named fuel first, then the best other fuel in the inventory (coal, planks, logs, sticks; never the item being smelted), topping up the furnace as the fuel slot empties. Tested in-game: 3 raw_iron with 1 plank + 3 sticks. With too little fuel, the error lists the fuel the bot has.
2. **The iron_nugget round-trip.** The LLM wrote "craft 3 iron_ingot", and the repair satisfied the nugget recipe (ingots → 27 nuggets → ingots). `find_problem` now treats a craft step for a smelted item as invalid, so it is removed and the repair puts in the smelting chain.

Tests: 3 new in `tests/test_planner.py` (the replayed LLM plan from this run, spare wood in both planners, no spare wood when the plan stays on the surface). 41 tests in total, all pass.

**Still not done:** the experiment runner, metrics and charts (§12). The body changes how the agent behaves, so those experiments must run with it in place. Core code freezes at the end of Week 2.

---

## 16. 2026-11-23: the experiment runner

`eval/run_experiment.py`, started with `./scripts/run.sh <config> --budget N`. It runs one experiment config across its seeds, each run in a fresh world.

**For every seed (one run):**
1. Stop the bot and server.
2. **Reset:**
   - Delete `server/world-seed<seed>/`, the reset `docs/interface.md` §6 describes. A world the runner didn't make (it has no `.craftmind_runner` marker) is **moved** to `backups/before-<experiment>/` instead, so dev worlds are never lost.
   - Empty `skills/library/`. Skills present before the experiment are moved to `backups/`, and each run's skills are saved in its log folder.
   - Delete the bot's memory of that world.
3. Start the server (the world is generated again from the seed) and the bot sandbox, and wait until both are ready. Check that the inventory is empty.
4. Run the agent with the budget. After `--max-minutes` (default 90) the agent gets SIGTERM: it stops after the program that is running and still writes `summary.json`. The task in progress gets `cut_off: true`, so it isn't counted as a real failure.
5. Save the learned skills to `logs/<run_id>/skills/` and append a row to `eval/results/<experiment>/runs.jsonl`: start position, biome, summary, minutes, exit code.

**Also:**
- `experiment.json` records the config, game settings, seeds, budget, the models Ollama has, and a **code fingerprint**: a hash of `agent/`, `bot/src/` and `game.yaml`. Results can then be matched to a code version, which matters with the Week 2 freeze.
- `reset_world: per_task` runs every task in its own fresh world (a `tasks:` list in the config, or `--task`).
- **Refuses to start:** with TODO values in the config (except `attempt_budget` when `--budget` is given), seeds not in `game.yaml`, Ollama down, or a server or bot already running (unless `--takeover`). One broken run doesn't stop the others.
- `--dry-run` prints what would be reset and changes nothing.
- `agent.main` gained `--run-id` and a graceful SIGTERM stop.

**Tests:** `tests/test_runner.py` (4): a runner-made world is deleted, other worlds are moved, a dry run changes nothing, and skills are moved aside. 45 tests in total, all pass.

**Live test** (`--name test-runner`, `full.yaml`, seed 24680, budget 30, 3-minute limit): the dev world was moved to `backups/before-test-runner/`. The bot spawned in a fresh plains world with an empty inventory. The curriculum completed 4 of 5 tasks (crafting_table, 4 oak_log, 4 stick, 8 cobblestone) in 13 attempts. At 3 minutes the agent stopped cleanly mid "4 coal", 7 skills were saved, and the bot and server shut down.

**Not decided yet: `attempt_budget`** (TODO in every config; it must be the same for all of them). For scale: the curriculum used about 14 s per attempt in the test, and the clean iron pickaxe run took 22 attempts. 150 attempts is about 35–45 minutes per run, so 6 configs × 3 seeds = 18 runs is about 11–14 hours in total. `extension.yaml` still has TODO flags.

---

## 17. 2026-11-23: metrics and charts

**`eval/metrics.py`** computes one run's metrics from its log folder (`python -m eval.metrics logs/<run_id>`):
- **Unique items:** every item the bot held at any point, as a curve over attempts and as the final count.
- **Milestones:** the attempt at which it first held a crafting table, a wooden / stone / iron / diamond pickaxe, a furnace, an iron ingot, a diamond.
- **Tasks:** tried and succeeded. A task the time limit cut off counts as neither.
- **Attempts:** where they went: programs run, rejected by the checks, timeouts, interrupted by the body, reruns, deaths.
- **Cost:** LLM calls, tokens, LLM seconds and minutes.
- An **attempt** is one LLM-generated program, the budget's unit; a rerun of interrupted code belongs to the attempt it repeats.

**`eval/analyze.py`** groups runs by config across seeds (`python -m eval.analyze --all`, or by experiment folder, or `--runs`). It writes to `eval/results/analysis/`:
- `runs.csv` (one row per run) and `configs.csv` (mean, min and max per config).
- `summary.md`: report-ready Markdown tables for the main results, tech-tree milestones, where the attempts went, and every run. It warns when budgets differ, or when runs were stopped by the time limit instead of the budget.
- `unique_items.png`: unique items vs attempts, one line per config, the mean across seeds with a min–max band.
- `final_items.png` and `success_rate.png`: one bar per config, with the min–max range.

**Chart rules:** these follow the dataviz guidance.
- **Colour:** each config has a fixed colour from a validated colour-blind-safe palette (checked with its validator: every hard check passes), so the colours never change with ranking.
- **Marks and labels:** 2px lines, direct labels plus a legend, a light grid, and one y-axis.
- **Bars:** the bar charts use a single colour, with the config named on the axis.
- **Table view:** every chart's numbers are also in `summary.md` and the CSVs. This is required, since three light palette colours are below 3:1 contrast.
- `--all` skips experiments named `test-*` unless `--include-tests` is given.
- `matplotlib==3.11.2` was added to `agent/requirements.txt`.

**Tests:** `tests/test_metrics.py` (3): the curve, milestones, reruns and cut-off tasks from a synthetic run, grouping and outputs, and colours following the config. 48 tests in total, all pass.

**Test data** (`eval/results/analysis-test/`): `full` on 2 seeds and `baseline` on 2 seeds, budget 30, 4-minute limit. **These numbers mean nothing**: every run was stopped by the time limit, not the budget, and the summary says so. They did show one thing worth knowing for the real runs. In the same time, `baseline` (random tech-tree tasks) reached a stone pickaxe, while the LLM curriculum spent its first attempts on small steps (4 sticks, a crafting table). With a proper budget and time limit this may even out; it's something to watch in the real results.

---

## 18. 2026-11-23: first full experiment, and survival fixes

### The first `full` experiment (superseded)

`attempt_budget: 150` was decided and set in **every** config. `full` was run on all 3 seeds with a 120-minute limit per run: `eval/results/superseded-20261123-194343_full/`.

| Seed | Result |
|---|---|
| 12345 | 20/26 tasks, 33 unique items, **iron pickaxe at attempt 41**, then an iron sword, axe, helmet and leggings. 1 death. 52 min. |
| 67890 | 13/25 tasks, 24 items, best tool a stone pickaxe (first iron ingot at attempt 116). **3 deaths**, 54 timeouts, 38 interruptions (26 of them low air). 58 min. |
| 24680 | **Incomplete:** Claude Code killed the experiment at attempt 56 because the laptop ran low on memory (Ollama 4.3 GB, the Minecraft server, the bot, and desktop apps including the Minecraft launcher, Discord and Spotify). Up to then: 15/16 tasks, iron pickaxe and sword. |

The experiment is marked **superseded** because the fixes below change the agent. Its two complete runs are still useful as a **"before the survival fixes" baseline**: `python -m eval.analyze eval/results/superseded-20261123-194343_full`. `analyze --all` skips `superseded-*` folders.

**Metrics bug found:** deaths right after an interruption weren't counted (the error type is "Interrupted", not "Death"). `eval/metrics.py` now counts death events: run 1 had 1 death, run 2 had 3.

### What went wrong

| Death | Health / food before | Night? |
|---|---|---|
| Shot by a skeleton while running away from it | 1 / 7 | yes |
| Creeper exploded while it ran from a zombie | 6 / 16 | yes |
| Killed by a drowned while swimming | 6 / 16 | no |
| Creeper: 20 → 8 → 0 in about a second | 20 / 20 | yes |

1. **It never healed.** Health only regenerates at food 18+, and the bot had **no food at any death**. Nothing made it get food, so damage added up over the run.
2. **Night on the surface:** 3 of 4 deaths.
3. **Creepers:** it reacted at 3–5 blocks and fled by planning a route, which was too slow.
4. **Running away doesn't work** against skeletons (they shoot it in the back) or the drowned (in water), and fleeing one mob led it into another.
5. **Too much water:** swimming cost the same as walking for the pathfinder (seed 67890: 26 low-air interruptions).
6. **After a death the curriculum aimed too high:** it proposed iron tasks with an empty inventory, and 7 tasks failed in a row.
7. **The verifier missed deaths** that came right after an interruption.

### The fixes (unit-tested, NOT yet tested in the game)

| # | Fix | Where |
|---|---|---|
| 1 | **Food and healing.** The body eats whenever hurt with food under 18 (health regenerates at 18+). When hungry with no food, it **hunts** a visible cow, pig, sheep or chicken between programs and eats the meat (raw chicken only when starving). The curriculum's `survival_task` puts food first: hungry (≤ 12), or hurt (≤ 12) with food under 18, and nothing to eat → "obtain 2 cooked_<meat>" (or raw meat if no furnace is possible). | `body.js`, `curriculum.py` |
| 2 | **Rest at night and to heal:** new `POST /rest` route. Before each step, the agent rests until morning if it is night and the step is **surface work** (trees, sand, animals; `is_surface_step`), and rests to heal at health ≤ 10. The body digs a covered hole and waits. No attempts are used, only real time (about 7 min per night; up to 2 min to heal). Rests are logged per task, and the metrics count them. | `index.js`, `body.js` (`rest`), `bridge.py`, `main.py` (`rest_if_needed`), `mcdata.py` |
| 3 | **Creepers:** they count from 10 blocks. Within 7 the bot **sprints straight away** (direct controls, jumping 1-block steps) instead of planning a route, and a program is stopped at 7 blocks instead of 5. | `body.js` (`flee`) |
| 4 | **Hide when weak:** at health ≤ 10 (was 6) it doesn't fight. With no mob right next to it, it digs in and covers up at any time of day (skeletons can't shoot through blocks). A mob more than 2.5 blocks away no longer interrupts the digging. | `body.js` |
| 5 | **Avoid water:** pathfinder `liquidCost` 1 → 6. | `primitives/index.js` (`setupMovements`) |
| 6 | **Rebuild after a death:** the curriculum remembers that the bot had a pickaxe. With none in the inventory, it rebuilds a wooden, then a stone pickaxe before anything else. | `curriculum.py` (`survival_task`) |
| 7 | **The verifier's `died()`** also looks at death events, so a death after an interruption fails the task. | `verifier.py` |

Survival tasks apply in **every** config (curriculum on or off), so the ablations stay comparable.

**Tests:** `tests/test_survival.py` (7): food first, food in the inventory is enough, failed food tasks aren't repeated forever, rebuilding after losing tools, surface steps, the rest policy, deaths after interruptions. 56 tests in total, all pass.

### To do next session

1. **Live-test the fixes** in a dev world, using server commands as in §15 (feed the server console from a file):
   - creeper approaching mid-program: it should sprint away at 7 blocks;
   - health 8 with a zombie at 6 blocks: it should dig in;
   - skeleton shooting at it when weak: it should dig in, not run;
   - hungry with no food and a cow in sight: it should hunt and eat;
   - night before a "mine oak_log" step: `/rest` until morning;
   - health 8 with bread: `/rest` heals;
   - a lake between it and a target: the route goes around.
2. **Rerun `full`** on all 3 seeds. Close memory-heavy apps first (the Minecraft launcher, Discord, Spotify), and preferably start it from a normal terminal, so Claude Code's low-memory cleanup can't stop it:
   `nohup ./scripts/run.sh configs/experiments/full.yaml --max-minutes 150 > full.log 2>&1 &`
   (Rests add real time: allow about 150 minutes per run.)
3. Then the other configs. `extension.yaml` still needs its feature flags.

---

## 19. 2026-11-30: live tests of the survival fixes

Setup: seed 24680 (`./scripts/start_server.sh 2`, console fed from a file), the bot rebuilt with `BODY_DEBUG=1`, scenarios made with server commands (`summon`, `damage`, `give`, `fill`, `time set`) and small `/execute` programs. The world is runner-made, so the next experiment resets it.

### Results

| Check (from §18) | Result |
|---|---|
| Night, rest until morning (`POST /rest until=day`) | **Pass.** Rested 253 s in a covered hole and woke up with the sun. |
| Health 3 with bread, rest to heal (`until=healed`) | **Pass.** Ate bread to food 20, dug in, health **3 → 16 in 27 s**. |
| Hungry, no food, a cow in sight | **Failed, then fixed** (bug 1). After the fix it hunted the cow, picked up 2 beef and ate both (food 5 → 11). Later it hunted a sheep on its own too. |
| Creeper approaching mid-program | **Pass.** It ran from 10 blocks, the program stopped at 6.8 blocks (`Interrupted`), **no damage** (health 20). |
| Health 8 with a zombie close | **The bot died twice, then fixed** (bugs 2 and 3). After the fixes, with a zombie right next to it, it sprinted away **without being hit**, healed, then fought and killed it at health above 10. With a zombie at 6 blocks it dug in with no damage. |
| Skeleton when weak (health 7, at night) | **Pass.** It dug in and covered up instead of running. It took one 3-damage hit before the cover was on. |
| A lake between it and the target | **Pass.** A 7×7 pool 2 blocks deep sat on the straight line. It walked around it (up to 4.1 blocks to the side) and was never in water (`liquidCost` 6). |
| At startup: health 3, night, 2 skeletons and a spider | It dug a 3-deep hole and covered it instead of fighting. |

Not tested live: rebuilding tools after a death, and the curriculum's food-first tasks. Both are on the agent side and have unit tests; the `full` rerun will exercise them.

### Bugs found and fixed (all in `bot/src/body.js`)

1. **Hunting could never fire.** Step 4 of `think()` (hunger) called `eat()` and returned whenever the bot wanted food, even with nothing to eat. So `chore()`, which does the hunting, was never reached in exactly the case it exists for. **Fix:** that step only runs when `bestFood()` finds something; otherwise it falls through to the chores.
2. **Running from a zombie doesn't work.** Except for close creepers, `flee()` used the pathfinder (`GoalInvert(GoalFollow)`), which re-plans as the mob moves. A zombie is faster than a walking, re-planning bot, so it hit it from behind until it died. This is how deaths 1 and 2 in §18 happened too. **Fix:** any mob within `CLOSE_SPRINT` (6) blocks gets the same straight-line sprint as a creeper. Sprinting outruns zombies.
3. **Digging in with a melee mob close is a trap.** Digging 3 blocks and placing the cover takes about 3 s, and a zombie covers 4 blocks in about 1 s. The bot died in its half-dug hole. **Fix:** when weak, it digs in only if the nearest melee mob is more than `HIDE_GAP_MELEE` (8) blocks away. Ranged mobs (skeletons etc.) keep the old 4-block rule. `hideReason()` doesn't start a hole with a melee mob within 8 blocks. A hole being dug is abandoned (and the bot runs) when a melee mob comes within 4 blocks (was 2.5).

Also added: with `BODY_DEBUG`, the body prints its state every 5 s (active action, job, shelter, resting, threats, prey). That is how bug 1 was found.

**Tests:** 56 Python unit tests pass. The body has no unit tests; the live checks above are the evidence.

### To do next

1. **Rerun `full`** on all 3 seeds. Close memory-heavy apps first, and start it from a normal terminal:
   `nohup ./scripts/run.sh configs/experiments/full.yaml --max-minutes 150 > full.log 2>&1 &`
2. Then the other configs. `extension.yaml` still needs its feature flags (a team decision).
3. Core code freezes around 2026-12-01: any later change to the bot or agent means rerunning experiments.

### The `full` rerun (started 2026-11-30)

- **The first attempt (`superseded-20261130-113906_full`) lost seed 12345 after 30 s.** Docker logged the bot container being killed at 11:39:49 with exit code 129 (SIGHUP): the terminal it was started from was closed. `nohup` protects the runner, but its `docker run` child re-enables SIGHUP and forwards it to the bot. Seed 67890 had just started when it was stopped and restarted.
- **The rerun, `eval/results/20261130-114948_full/`,** started at 11:49 with all 3 seeds. The runner and Ollama were both started with `setsid nohup ... < /dev/null`, so they have no terminal and closing windows can't stop them. Ollama's log: `~/ollama.log`.
- For future runs, always start with `setsid nohup`, not just `nohup`.

### `full` results (`eval/results/20261130-114948_full`, finished 15:15)

All 3 seeds used the full budget of 150 attempts (65–72 min each, including 11–19 min of rests).

| Seed | Tasks | Unique items | Iron pickaxe | Deaths | Timeouts | Interruptions | Rests |
|---|---|---|---|---|---|---|---|
| 12345 | 16/33 (49%) | 28 | yes | 1 (zombie) | 46 | 28 | 2 |
| 67890 | 18/32 (56%) | 35 | yes | **7** (3 drowned, 3 Enderman, 1 zombie) | 25 | 43 | 4 |
| 24680 | 9/20 (45%) | 17 | no (stone) | 1 (zombie) | 12 | 5 | 7 |

Compared with the run before the survival fixes (`superseded-20261123-194343_full`, 2 complete seeds): seed 67890 did better (18 vs 13 tasks, 35 vs 24 items, iron pickaxe this time) but died more (7 vs 3). Seed 12345 did worse (16 vs 20 tasks, 28 vs 33 items, 46 vs 15 timeouts). With one run per seed, part of this is run-to-run variance.

**New death causes, not fixed yet:**
1. **Endermen (3 deaths).** Between programs the body looks at the nearest mob (`chore()`, `bot.lookAt`), and looking at an Enderman's head is what provokes it. Running away doesn't work either, because it teleports. Likely fix: never look at an Enderman, and don't flee from one (fight it, or get under a 2-block ceiling, where an Enderman is too tall to follow).
2. **Drowning while digging down (3 deaths).** All 3 happened in `exploreUntil('down')` programs searching for iron, and no low-air or swim event was logged, so the swim reflex never fired. Probably a water pocket broken into from a 1×1 shaft. Needs a live test to find out why `breathe()` didn't trigger.

### Where the 450 attempts went (analysis of `20261130-114948_full`)

Outcomes: 116 succeeded, 212 errors, 83 timeouts, 76 interruptions (7 more records were rejected by static checks).

| Sink | Cost | What happens |
|---|---|---|
| **Searching underground for surface things** | ~50 attempts (seed 24680) | It needed oak logs while at y 16 in a tunnel, and walked back and forth along it (x −50…−13) for 50 programs. Searches never go up to the surface. |
| **Water** | 62 of 76 interruptions are low air; 3 drownings | Mostly while mining and digging down. `liquidCost` 6 keeps walking routes out of water, but not digging. |
| **A far crafting table** | 43 craft timeouts, 5 "no crafting_table in inventory" | At y 25 with the only table 93 blocks above and no wood for a new one, `craftItem` walks toward it (allowed 45 s) inside a 20 s program, and times out again and again. |
| **Food searches for one animal** | 43 failed cow searches | The food task asks for cooked beef, so it searches only for cows, even when other animals could be around. |
| **Digging down for ore** | 43 failed legs (25 iron, 18 coal) | Short 15 s shafts at random spots, not mining at the depth where the ore is common. |
| **Endermen** | 3 deaths | Provoked by the body's glance at mobs. |

---

## 20. 2026-11-30: fixing where the attempts went

The fixes for the sinks found in §19, in order of attempts lost. Each one was tested live on seed 24680 (server commands, `/execute` programs, `BODY_DEBUG=1`).

| # | Sink (§19) | Fix | Where | Live test |
|---|---|---|---|---|
| 1 | Searching a tunnel for trees (~50 attempts) | A horizontal `exploreUntil` while **underground** (natural ground overhead; leaves, logs and built blocks don't count) first **climbs to the surface**, then walks. Climbing is a **pillar up**: clear the block above, jump, place dirt or cobblestone underneath. It stops at water or lava above. The pathfinder's own towers stalled in tunnels (route found, then "stuck" resets every 3.5 s, never digging). A program that climbed 2+ blocks counts as progress, like a search leg, up to 30 per step (`climbed`, `MAX_CLIMB_LEGS`). | `primitives/index.js` (`underground`, `climbToSurface`, `pillarStep`), `codegen.py` | **Pass.** In the tunnel where seed 24680 was stuck (y 16): 2 blocks per program by hand, 9 per program with a wooden pickaxe; reached the surface at y 66 and walked on. |
| 2 | Water (62 low-air stops, 3 drownings) | **(a) A Mineflayer 4.39 bug:** `entities.js` sets `bot.oxygenLevel` from the air of **any** entity, so a fish, squid, axolotl or drowning mob nearby made the bot "run out of air" on dry land. Lush caves (where most stops happened) are full of them. The swim reflex then took control, so the bot couldn't walk, and programs were stopped. Live: client air −1, server air 300 (full), in a dry tunnel. **Fix:** `bot.oxygenLevel` now comes only from the bot's own metadata. **(b)** The pathfinder never lands in water deeper than 1 block (it used to drop into flooded caves), and kelp, seagrass and bubble columns count as water, so it won't break blocks next to them. | `index.js`, `primitives/index.js` (`setupMovements`) | **Pass.** Digging down onto a hidden chamber flooded 4 deep: it went around the chamber down to y 16, never in water. Air reads 20 in the dry tunnel. |
| 3 | A far crafting table (43 timeouts) | **Take the table along:** `exploreUntil` picks up a crafting_table within 6 blocks if it isn't carrying one. `craftItem` places the carried one when no table is known (it already did when the known one was over 24 blocks away). | `primitives/index.js` (`takeTableAlong`, `craftItem`) | **Pass.** It picked the table up when it left, then placed it and crafted a stone pickaxe. |
| 4 | Food searches for cows only (43 failures) | **Hunt on the way:** while walking in `exploreUntil`, a hungry bot with no (good) food kills any food animal it sees (cow, pig, sheep, chicken, rabbit, mooshroom). **Agent:** a survival food task ends when the bot no longer needs food, whatever it ate (`needs_food`). Before, eating raw beef as soon as it got it meant "2 cooked_beef" could never be met. Also: with no sword or axe it fights with a pickaxe or shovel (stone pickaxe 3 damage, fist 1), and the body equips its **best** weapon (it used to keep any weapon-like item it held). | `primitives/index.js` (`preyOnTheWay`, `huntOnTheWay`), `curriculum.py`, `main.py`, `body.js` | **Pass.** Searching for a cow while hungry, it hunted a pig and a sheep on the way and ate (food 8 → 19). Holding a pickaxe, it switched to its sword for a zombie. |
| 6 | Endermen (3 deaths) | It never glances at an Enderman (looking at one provokes it). An Enderman is a threat only once it hurts the bot, and the bot never runs from one, because it teleports (it fights instead; escaping lava still comes first). | `body.js` | **Pass** for a calm Enderman 4 blocks away for 30 s: no glance, no fight, no damage. A provoked one teleported away, so fighting one wasn't tested. |

Not done (planned later): #5, digging for ore at the right depth instead of short shafts at random spots.

**Tests:** 58 Python tests pass (2 new: `test_needs_food_ends_when_fed_by_any_food`, `test_climbing_out_counts_as_progress`).

**Next:** rerun `full` (with `setsid nohup`) to measure these against `20261130-114948_full`, then the four ablation configs.

---

## 21. 2026-12-02: results of the §20 rerun, and a runaway LLM reply

### `full` rerun with the §20 fixes (`eval/results/20261130-163602_full`)

| Seed | Tasks | Success rate | Unique items | Iron pickaxe (attempt) | Deaths | Timeouts | Attempts used |
|---|---|---|---|---|---|---|---|
| 12345 | 15/26 (before: 16/33) | 58% (49%) | 28 (28) | no (yes, 28) | 2 (1) | 57 (46) | 150 |
| 67890 | 24/28 (18/32) | 86% (56%) | 32 (35) | yes, 27 (31) | **0** (7) | 43 (25) | 150 |
| 24680 | 14/15 (9/20) | 93% (45%) | 21 (17) | **yes, 52** (never) | 0 (1) | 8 (12) | **59, stopped early** |

Numbers in brackets are from the "before §20" run `20261130-114948_full`. Deaths went from 9 to 2: none from Endermen and none from drowning. Seed 24680 reached an iron pickaxe for the first time. Seed 12345 got its first iron ingot only at attempt 114 and never made the pickaxe. With one run per seed, part of this is variance.

**Seed 24680 stopped after 59 of 150 attempts** with "Ollama not reachable … timed out". Ollama was running. One `/api/chat` reply looped until it filled the 8192-token context (`n_tokens = 8160, truncated = 1`). It took 10 minutes and hit the client's 600 s timeout, and `LLMError` ends a run. Every other reply in the logs is at most 690 tokens (p99: code 304, plan 412, curriculum 111).

### Fix

- `agent/llm/client.py`: `num_predict: 1536` (about twice the longest real reply). A looping reply now stops within seconds. Its text is cut off, so it fails as a normal attempt (bad code or JSON) instead of ending the run.
- A timeout now reports "gave no reply within N s" instead of "not reachable", so it can't be mistaken for Ollama being down.
- `llm.jsonl` records `done_reason` (`length` means the reply hit the cap).
- Test: `tests/test_llm_client.py` (59 tests pass).

Seed 24680 must be rerun anyway, and the agent changed, so the next `full` run (with extensions A and B) replaces this one.

---

## 22. 2026-12-02: the two extensions, A (the reactive body) and B (the recipe-checked planner)

Written on 2026-11-30 while `20261130-163602_full` was running, saved in `backups/pending-extensions-20261130/` (`extensions.patch` is the diff), and applied today. `configs/experiments/extension.yaml` (TODO flags) is replaced by two ablation configs. Each turns off one part of CraftMind that Voyager doesn't have; comparing it with `full` measures what that part adds.

| | A: `ext_no_body.yaml` (`use_body: false`) | B: `ext_no_planner.yaml` (`planner: none`) |
|---|---|---|
| Turns off | The reactive body: reflexes (fight, flee, eat, swim, dig in, escape lava), emergency stops, rests, chores, hunting on the way, and the curriculum's food-first and rebuild-tools tasks | The step plan, checked against the recipes |
| Instead | The bot does nothing by itself, like Voyager's. Programs run 60 s (the game's maximum). The code prompt says the code must keep the bot alive | The whole task is one `obtain` step, like Voyager. The code writer works out what to gather, craft and smelt. A failed program that gained items counts as progress (up to 30 per task, `MAX_PROGRESS_LEGS`) |
| Code | Bot: `POST /body {"enabled": bool}` (`body.js` `setEnabled`, `index.js`; `/health` reports `body_enabled`; interface v2.2). Agent: `bridge.set_body` is sent at the start of every run, so a bot left over from another run can't keep the wrong setting; `system_prompt(body)`; `Curriculum(survival=...)`; no `rest_if_needed` | `NoPlanner` (`planner.py`), the `obtain` action (`steps.py`), `verify_task` for it (`verifier.py`), `progressed()` (`codegen.py`) |

Every other config now states `use_body: true`. `eval/analyze.py` orders the configs as full, baseline, the three ablations, then ext_no_body and ext_no_planner.

**Tests:** 64 pass (5 new in `tests/test_extensions.py`). **Not yet:** a rebuilt bot image and a live test of A, B and §20 #5 (digging for ore at the right depth).

---

## 23. 2026-12-02: live tests of #5, A and B, and a fix to climbing

Seed 24680, server commands, programs through `/execute`, `BODY_DEBUG=1`. Logs: `logs/livetest-20261202-ext_no_planner*`.

**Bridge port 3000 → 3100** (`.env` `BOT_BRIDGE_PORT`): another local app (a Next.js dev server) holds port 3000, so the bot container couldn't start. The bot script, the runner and the agent all read the port from `.env`.

| Test | Result |
|---|---|
| **Climbing (§20 #1, used by #5)** | **Failed, then fixed.** From y 14, "climbing up" made no progress for a whole program: the server refused every block ("the block is still air"). `pillarStep` placed the block as soon as the jump reached +1.0, after about 2 ticks, while the server still had the bot inside that space. **Fix:** place near the top of the jump, +1.15 (about 4 ticks). Placement then worked every time the bot could jump. After the fix it climbed 13 blocks in one program (y 16 → 29). The §20 live test had passed, probably by chance (timing). |
| **#5 ore depth bands** | **Pass.** "mine 3 coal_ore" from y 14: "below where this ore is common (y 40 to 72): climbing up", reached y 40 and strip-mined sideways, mining iron and copper in the walls. It found no coal in 3 programs there (mostly andesite). "mine 3 iron_ore" from y 40: "digging down to where this ore is common (y 8 to 24)" → y 22. |
| **A: the body off** | **Pass.** `POST /body {"enabled": false}`: `/health` shows `body_enabled: false`, and `/rest` answers "the body is off". A zombie 2 blocks away killed the bot in 9 s with no reaction (like Voyager's bot). Body back on: it killed a new zombie in 2 s at full health. |
| **B: no planner** | **Pass (the mechanics).** The plan is one step, `obtain 1 stone_pickaxe`. A program that gained items (planks) counted as progress, so the task got 11 attempts instead of 9. The task failed: without a plan the 4B model searched for a crafting table instead of crafting one, and walked around for logs in plains. That is the kind of result the ablation measures. |

Seen, not fixed:
- A death between programs fails the next attempt, by design: the first B test failed at once because of test A's zombie death.
- Climbing from below stops at the bottom of the band (y 40 for coal), not the middle.
- Some `exploreUntil('down')` programs ran over the 20 s limit (Timeout) while mining ores in the tunnel walls. The progress is kept.

`bot/src/primitives/index.js` changed, so the bot image is rebuilt. 64 tests pass.

---

## 24. 2026-12-02: the final `full` run (`eval/results/20261202-203428_full`)

The code from §20–23: the survival fixes, the LLM reply cap, extensions A and B (both on in `full`), #5 ore bands, and the climbing fix. Ran 20:34–23:36. All 3 seeds used the full budget of 150 attempts (57–61 min each).

| Seed | Run | Tasks | Success | Unique items | Iron pickaxe (attempt) | Deaths | Timeouts | Interruptions |
|---|---|---|---|---|---|---|---|---|
| 12345 | before §20 | 16/33 | 49% | 28 | 28 | 1 | 46 | 28 |
| | §20 | 15/26 | 58% | 28 | no | 2 | 57 | 7 |
| | **final** | 14/21 | **67%** | **31** | **66** | 1 | 32 | 0 |
| 67890 | before §20 | 18/32 | 56% | 35 | 31 | 7 | 25 | 43 |
| | §20 | 24/28 | 86% | 32 | 27 | 0 | 43 | 3 |
| | **final** | 21/27 | 78% | 33 | 68 | **0** | 34 | 0 |
| 24680 | before §20 | 9/20 | 45% | 17 | no | 1 | 12 | 5 |
| | §20 (stopped at 59) | 14/15 | 93% | 21 | 52 | 0 | 8 | 0 |
| | **final** | 15/21 | 71% | **30** | **122** | 0 | 17 | 0 |

**Overall, compared with the run before §20:**
- **The iron pickaxe on all 3 seeds**, a first. Seed 67890 also made a full iron armour set.
- Deaths 9 → 1.
- Interruptions 76 → 0: the oxygen bug from §20 is gone.
- Mean success rate 50% → 72%, and unique items 26.7 → 31.3.

**Worse:** the iron pickaxe comes later (attempts 66, 68 and 122, against 28 and 31 before). Most of the delay is the issues below. One run per seed, so part of this is variance.

**Issues found in this run (not fixed yet):**
1. **`craftItem` hangs on a close but unreachable crafting table** (2 blocks up in a dark forest): 12 timeouts on `craft 1 furnace` on seed 12345. The iron-ingot tasks then failed too (14 attempts). The same bug cost 45 attempts on that seed in §20's run.
2. **Coal searches fail on every seed**: 17 attempts on seed 12345, 11 on seed 24680. Seed 12345 strip-mined at y 55, inside the coal band, for ~15 programs without seeing coal. Needs a look.
3. **Death by suffocation** (seed 12345, 21:16) while climbing to the surface (`pillarStep`) right after digging gravel. Probably falling gravel. It lost the iron pickaxe and 332 cobblestone, and then needed 18 attempts to find iron again.
4. **"Digging aborted"** (19 errors on seed 24680) in iron searches, possibly when a pickaxe breaks mid-dig. Pickaxes wore out 6 times on that seed.
5. The curriculum's rebuild task says "lost its tools (died)" even when the pickaxe only broke.
6. The coal "fact" in the code prompt still says "digs to y=16", but ore bands replaced that (#5). Steps that aren't ores ("mine 8 stone") use the default band, y 8–24.
7. The model resends identical code on 69% of retries (§20 run). It rarely changes anything when the cause is in the world.

## 25. 2026-12-03: fixes for §24 issues 1, 5 and 6

**1. The crafting-table hang (the top issue), with the same bug for furnaces.** Cause: `walkToStation` waited up to **45 s** for the walk to a table or furnace before giving up, but programs get **20 s** (`program_seconds`). So when a close table couldn't be reached (2 blocks up in a dark forest), every program timed out during the walk. `craftItem`'s fallback ("place the carried table or make a new one here") came after the walk, so it never ran. Seed 12345 of `20261202-203428_full` shows the chain: smelting failed at 45 s (furnace out of reach), then `craft 1 furnace` timed out at exactly 20 s, 12 times.
- `walkToStation` (bot/src/primitives/index.js) now aims for "the block is in reach and in sight" (`GoalLookAtBlock`, reach 4) instead of "within 2 blocks" (`GoalNear`), so a table 3.4 blocks away is often usable without walking.
- It gives up after 8 s for a station within 8 blocks, and never later than 6 s before the program's deadline (`ctx.deadline`). The fallback now has time to run.
- `smeltItem` gets the same fallback: if the furnace can't be reached and the bot carries a furnace or 8 cobblestone, it makes and places a new furnace next to itself.

**5.** The curriculum's rebuild reason now says "has no pickaxe any more (died, or it wore out)" instead of "lost its tools (died)".

**6.** The code-prompt fact (agent/mcdata.py) and the static-check message (agent/codegen/checks.py) no longer say `exploreUntil('down')` "digs to y=16". They now say it digs to the heights where the ore is common (the #5 ore bands).

Not changed: issues 2 (coal searches), 3 (suffocation), 4 ("Digging aborted") and 7 (identical retries; this is a finding for the report).

Results: 64 tests pass, `node --check` passes, and the craftmind-sandbox image is rebuilt. The fix has not been live-tested yet. Next: rerun `full`. If it comes out worse, `20261202-203428_full` stays the official result.

## 26. 2026-12-03: the other §24 issues (2, 3, 4 and the suffocation death)

Investigated from the per-attempt logs in `logs/20261202-203428_full_seed*/attempts/`.

**Issue 2: coal searches failed on every seed. There were two causes, both fixed.**
- **The "stuck at y=56" bug (19 programs across the 3 seeds).** `digDown` decided whether to tunnel or descend with `underground()`, which looks for a roof within 64 blocks. But the bot digs its own 1×1 shaft, so the sky shows through it. At the bottom it thought it was still on the surface. It aimed for `GoalY(max(mid, y-4))`, which equals its current height once it reaches the middle of the band (56 for coal). It never moved, counted itself stuck 4 times and returned null, program after program (seed 12345: 4, seed 24680: 7, seed 67890: 8, two of them in iron searches). The fix: `underground()` also counts the bottom of a narrow shaft (solid walls on all 4 sides for 4 blocks up, `inShaft()`). The descend goal now always moves at least 3 blocks.
- **The coal band was too low.** Coal is most common around y 96 (1.18+ generation). At y 40–72, copper is more common. Seed 12345 tunnelled at y 55 and found copper 6 times but coal never, and the §23 live test found no coal at y 40 either. The band is now **y 48–112**.

**The suffocation death (issue 3 in §24).** The bot was hungry, climbing a pillar (`pillarStep`) to look for cows. It dug gravel above its head, waited 4 ticks, and saw the spot empty because the next gravel was still falling. It jumped, the gravel landed on its head, and the body's dig-out reflex couldn't keep up with the gravel column (health 8 → 0 in about 4 s). The fix: `pillarStep` now waits until no `falling_block` entity is above its column before jumping (up to 12 tries, not 6), and it refuses to climb while sand or gravel is still falling.

**"Digging aborted" (issue 4 in §24; 27 errors on seed 24680).** It wasn't pickaxes breaking: most of the aborted programs still had a pickaxe. The model's iron code tries `exploreUntil('down', 15)` and then `exploreUntil('east', 15)` with 1–2 s left. That second call starts climbing to the surface, and the dig in `pillarStep` gets cancelled ("Digging aborted" from Mineflayer, probably the pathfinder stopping after the last walk, not confirmed). The fixes: a horizontal `exploreUntil` no longer starts a climb with less than 5 s left (it returns null and the next program climbs), and `pillarStep` retries an aborted dig instead of failing the program.
- Separately, seed 24680's iron search did work as designed: about 200 blocks of new tunnel at y 21–24 found only 2–3 iron. That's bad luck with the map, not a bug.

**Identical retries (issue 7 in §24): not a bug, a finding for the report.** In this run, 142 of 244 retries resent the same code. But 107 of the retries followed "searched and found nothing" and 63 followed a timeout. For a search, resending the same code is correct, because `exploreUntil` continues where the last program stopped. After a real primitive error (PrimitiveError, with a message about what's missing), the model changed its code 17 times out of 22.

Results: 64 tests pass, `node --check` passes, and the craftmind-sandbox image is rebuilt. These fixes are not live-tested.

## 27. 2026-12-03: a sweep of every failed attempt in the §24 run

I ranked all failed attempts in `logs/20261202-203428_full_seed*/attempts.jsonl` by step and by error, to find problems not on the §24 list. Iron searches account for most of them (163), coal searches for 53. §26 covers those. Three new problems, all fixed:

**1. Big smelts can never finish.** A furnace makes one item in about 10 s, and programs are capped at 60 s. So "smelt 8 raw_iron" (iron chestplate, seed 67890) timed out again and again. `smeltItem` also only took the ingots out at the end, so each timeout left the input and the finished ingots inside the furnace. The next program then failed with "need 8 raw_iron, have 3". That cost 9 attempts for the chestplate and 3 more for the leggings.
- `split_long_steps` (agent/planner/steps.py, called in main.py after each plan and replan) splits smelt steps into steps of at most 4 (15 + 11×4 = 59 s ≤ 60).
- `smeltItem` takes finished items out as they come, so a timeout keeps them. When it opens a furnace, it first takes back what an earlier program left there (output and input). If something was finished, it smelts only the input that's left. When the bot is short of input, it still opens a known furnace to look for leftovers before failing.

**2. Grabbing ores in the tunnel walls ignored the deadline.** `grabOresInReach` takes up to 8 ores, each with a walk of up to 8 s, and never checked the program's time. 16 timeouts came right after "mined … seen in the tunnel wall". It also mined copper without limit: the bots ended with 33, 93 and 68 raw copper they never used. The fix: it stops when less than 6 s are left, and skips ores other than coal and iron once the bot has 8 of the drop.

**3. The planner could plan to mine a storage block.** The LLM planner wrote "mine 1 raw_iron_block | craft 9 raw_iron" (seed 12345), and the plan check accepted it. The step failed 4 times. Now `find_problem` (agent/planner/recipe.py) rejects mining a crafted storage block (`raw_iron_block`, `coal_block`, …) with a message telling the planner to mine the ore instead.

**Checked, not changed:** 13 iron timeouts with no events were partial successes (it found the vein, mined 1–2 and ran out of time, and the next program continued). Cow searches (21 failures) are ordinary search misses.

Results: 66 tests pass (2 new ones: storage block, smelt split), `node --check` passes, and the image is rebuilt. Not live-tested.

## 28. 2026-12-03: live tests of §25–27, and three fixes they found

Seed 24680, peaceful, scenes built with server commands far from spawn (x 3390–3600), programs through `/execute` with the step timeouts the agent uses. The runner resets the world and the bot's memory per seed, so these scenes don't reach the experiments.

| Test | Result |
|---|---|
| **Coal search from the surface (§26: shaft fix and new band)** | **Pass.** It started in a forest at y 66, dug down, and tunnelled at y 55 → 48. It moved in every program (no "stuck at y=56"), and found and mined 4 coal on program 13. Still slow: about 5–9 blocks of tunnel per program with a stone pickaxe. |
| **Smelting through a timeout (§27)** | **Failed twice, then fixed, then pass.** "smelt 6" stopped at 25 s and kept its 2 ingots (they used to stay in the furnace). The follow-up "smelt 4" first returned after 0.7 s without smelting: right after taking the leftover input back, it read the inventory as 0. **Cause:** `bot.inventory` doesn't update while the furnace window is open. **Fix:** count the input as it's taken back, instead of re-reading the inventory. After that: it took back 4 leftover raw_iron and smelted them (6 raw_iron in, 6 ingots out). |
| **Climbing under gravel (§26)** | **Failed, then fixed, then pass.** With gravel resting on the block above its head, waiting for falling blocks to land did not help. Gravel falls *through* the bot and lands at its feet, so the bot was buried again and again (16 hits in 12 s; it lived only because peaceful heals). **Fix:** `stepAside`: if the block above, or the one on top of it, is sand or gravel, the bot digs a 1×2 space beside itself where that column is clear, steps in, and climbs there. After that: "stepped aside" at 1.5 s, reached the surface, no damage (passed twice, the second time after the stop fix). |
| **Close but unreachable crafting table (§25)** | **Pass (no path).** Table on a bedrock pillar outside a bedrock pit: the pathfinder found no path, so it placed a new table at once (0.9 s). |
| **Reachable table at the end of a long detour (§25, the §24 case)** | **Failed 3 of 5 runs, then fixed, then 4 of 4 pass.** A table 6 blocks away behind a 2-high bedrock wall, reachable only around a 90-block wall. The walk now gives up at 8 s (it used to wait 45 s and use the whole 20 s program). But the new table often wasn't placed: "Path was stopped before it could be completed". **Cause:** in mineflayer-pathfinder, `stop()` only sets a flag. The flag is acted on at the next path node or at the *next* `setGoal`, which it then cancels. So the move right after a timed-out walk (here `placeItem`) got cancelled. This is very likely also the "Digging aborted" seen in §24 (a pending stop calls `bot.stopDigging()`). **Fix:** `stopPathfinder()` calls `setGoal(null)` right after `stop()`, so the stop happens at once. It's used in `goTo`'s timeout, in `goToWatching` when something is found, and in the body's `walk`. After that: 4 of 4 passed, in about 9 s each. |

Also: the three places where the new-table fallback swallowed errors now log the reason ("couldn't set up a new crafting_table here: …").

Afterwards: the coal search ran again and passed (found and mined coal), and the gravel climb passed. 66 tests pass, and the image is rebuilt.

Seen, not changed: the error for a recipe that needs a crafting table says "not enough materials … 8 cobblestone (have 206)" before it mentions the table. That's misleading when the table is the only thing missing (seen when a program ran before the bot's first scan after a restart).

## 29. 2026-12-03: the `full` rerun with the §25–28 code (`eval/results/20261203-184859_full`)

18:49–21:32, the same settings as §24 (seeds 12345, 67890, 24680; a budget of 150; a fresh world per seed; code hash 5d25f973fde7). All 3 seeds used their whole budget, with no crashes and no interruptions of the runner. Compared with `python -m eval.analyze eval/results/20261202-203428_full eval/results/20261203-184859_full`.

| Mean over 3 seeds | §24 run | This run |
|---|---|---|
| Tasks succeeded | 16.7 (14, 21, 15) | **21.7** (23, 22, 20) |
| Success rate | 72% | 74% |
| Iron pickaxe reached | 3 of 3, at attempt 85 (66, 68, 122) | 3 of 3, at attempt **61** (40, 58, 84) |
| First furnace | attempt 40 | attempt 30 |
| Timeouts | 27.7 | **18.3** |
| Coal tasks | failed on all 3 seeds | **succeeded on all 3** |
| "Digging aborted" errors (seed 24680) | 27 | **0** |
| Unique items | 31.3 | 31.3 |
| Deaths | 1 (suffocated under gravel) | **3** (2 zombies, 1 fall) |
| Attempts on cooked_beef | 23 | **78** |

**Verdict:** this run is better on progress (5 more tasks per seed, the iron pickaxe 24 attempts sooner, a third fewer timeouts), and the §25–28 fixes all held: no stuck table or furnace walks, no "stuck at y=56", no gravel suffocation, no "Digging aborted". It becomes the official `full` run. Because the bot gets further, it now reaches late tasks it never tried before (iron helmet, leggings, boots); these fail often, mostly for lack of attempts.

**What got worse:**
- **Deaths, 1 → 3.**
  - Seed 12345, 19:36, "slain by Zombie": after 20 failed cow searches in a dark forest, the body stopped the program at 10/20 health with a zombie close, and the bot died anyway.
  - Seed 67890, 19:58, "slain by Zombie".
  - Seed 67890, 20:09, "fell from a high place", during `mineBlock('oak_log', 3)` in a sparse jungle (probably a log high up a tree or a ledge; the logs don't show the exact position).

  None of these touch code changed in §25–28. Each death cost only about 5 attempts to rebuild (the wooden pickaxe and furnace came back within a minute).
- **Cow searches cost 78 attempts, 17% of the budget.** Seed 12345 alone spent 47 (36 of them "needed 2 more beef, got 0"): the dark forest has almost no cows, and each program walks 15 blocks in one direction. Both zombie deaths happened during these searches. This is the biggest remaining waste. Not fixed: the code is now frozen for the ablation runs; it is a finding for the report.
- The curriculum's LLM still proposes "obtain 1 coal_ore" (twice per seed on 2 seeds). The planner rejects it at once, so it costs no attempts.

**Next:** freeze the code (no more changes to agent/ or bot/src) and run the 6 other configs: baseline, no_curriculum, no_self_correction, no_skill_library, ext_no_body, ext_no_planner (about 1 hour per seed, 3 hours each).

## 30. 2026-12-06: the 6 ablation/extension runs, as one overnight queue

The code is frozen at hash `5d25f973fde7`, the same as the official `full` run (§29). New script `scripts/run_queue.sh` runs, in order: baseline, no_curriculum, no_self_correction, no_skill_library, ext_no_body, ext_no_planner. Each uses 3 seeds, a budget of 150 and at most 90 min per seed. If one config fails, the queue logs it and goes on to the next. Started 09:10 with `setsid nohup`. Log: `queue-20261206.log`. Results: `eval/results/20261206-*_<config>`. It should take about 18 h, so it ends around 03:00 on 2026-12-07 (27 h at most if every seed hits its 90 min limit). Ollama was started by hand again (`~/ollama.log`).

**Finished 01:12 on 2026-12-07** (16 h 2 min). All 18 seeds ran with no crashes and no failed configs. Analysis: `python -m eval.analyze` on the 7 experiments, saved in `eval/results/analysis/` (the old 2026-11-30 analysis was moved to `eval/results/analysis-20261130/`).

| Config | Tasks succeeded | Success rate | Iron pickaxe (attempt, runs) | Unique items | Deaths | Stop |
|---|---|---|---|---|---|---|
| **full** (`20261203-184859_full`) | **21.7** (20–23) | 74% | 61, 3/3 | 31.3 | 1 | budget |
| baseline | 13.7 (12–15) | 39% | 80, 3/3 | 29.7 | 0.7 | no tasks left (80–124 attempts) |
| no_curriculum | 15.3 (7–22) | 75% | 84, 3/3 | 31.7 | 1.3 | budget |
| no_self_correction | 18.3 (14–25) | 39% | 67, 3/3 | 31.7 | 1 | no tasks left (87–135 attempts) |
| no_skill_library | 21.0 (17–26) | 78% | 63, 3/3 | 35.0 | 1.3 | budget |
| ext_no_body | 20.3 (19–23) | 67% | **46**, 3/3 | 29.0 | 1.3 | budget |
| ext_no_planner | **8.7** (4–17) | **32%** | never (0/3) | 20.3 | **4.3** | budget |

Means over 3 seeds (min–max). Folders: `eval/results/20261206-091055_baseline`, `-112224_no_curriculum`, `-141450_no_self_correction`, `-165654_no_skill_library`, `-194726_ext_no_body`, `-224606_ext_no_planner`.

**Findings (3 seeds each, so only large effects are firm):**
- **full vs baseline:** +8 tasks, success 74% vs 39%, iron pickaxe 19 attempts sooner. Baseline runs out of its fixed task list before its budget.
- **Planner (extension B): the largest effect.** Without it, no seed got a furnace or iron, only 1 of 3 got a stone pickaxe, and deaths rose to 4.3. Seed 67890 skipped the wooden pickaxe, then could not mine stone and spent 127 failed attempts stuck at the start of the tech tree (4/32 tasks).
- **Self-correction: large.** Without it, success drops to 39% (same as baseline). The bot tries more tasks (47 vs 29), fails most, and the curriculum runs out of tasks.
- **Curriculum: likely helps, noisy.** Same success rate, but 6 fewer tasks and the iron pickaxe 23 attempts later. Random tasks are sometimes too hard too early (one seed: 7 tasks).
- **Skill library: no measurable effect.** Equal to `full` on every measure. Likely cause: the primitives already do the heavy lifting, so saved programs add little. Report as a negative result.
- **Reactive body (extension A): mixed.** With it: slightly more tasks (21.7 vs 20.3) and success (74% vs 67%). Without it (60 s programs): iron sooner (46 vs 61) and fewer timeouts (11 vs 18), since long mining and smelting jobs fit in one program. Deaths are the same. This config changes two things at once (the body and the program length), so the cause can't be separated.
- No config got a diamond.

**Note:** Ollama's model runner used ~8.8 GB of RAM: llama-server's prompt cache (`--cache-ram`, default 8192 MiB) filled up during the run. It is capped, not a leak, but it left only ~2–3 GB free. For future runs consider a smaller cache.

## 31. 2026-12-07: 5 seeds for every config, and a clean body ablation

**Why.** With 3 seeds only the large effects of §30 are firm. The curriculum result is noisy (7, 17 and 22 tasks without it), and the skill library's "no effect" can't be told apart from noise. `ext_no_body` also changes two things at once (no body **and** 60 s programs instead of 20 s), so §30 couldn't say which caused its earlier iron pickaxe.

**Changes (no behaviour change):**
- `configs/game.yaml`: `world_seeds` gets 2 more seeds, 13579 and 97531. Indices 0–2 (the old seeds) are unchanged. agent/ and bot/src are unchanged: the code fingerprint was still `5d25f973fde7` before this edit. It is now `9df38159e570` only because game.yaml is part of the hash.
- New config `configs/experiments/ext_no_body_20s.yaml`: the body off, 20 s programs (same as `full`). Then full vs ext_no_body_20s = the body's effect, and ext_no_body_20s vs ext_no_body = the effect of program length.
- `scripts/run_queue.sh` now takes configs as arguments (`name@seeds` for a per-config seed list, or `--seeds` for all). With no arguments it runs the §30 queue as before. `scripts/start_server.sh`: comment updated for 5 seeds.
- 66 tests pass.

**Run.** Started 15:09 on 2026-12-07 with `setsid nohup`, log `queue-20261207.log`. In order: full (seeds 13579, 97531), ext_no_body_20s (all 5 seeds), then baseline, no_curriculum, no_self_correction, no_skill_library, ext_no_body and ext_no_planner on the 2 new seeds. That's 19 runs, ~1 h each, so it should end around 10:00–14:00 on 2026-12-08 (at most 28.5 h if every run hits its 90 min limit). Results: `eval/results/20261207-*`. `eval.analyze` groups runs by config name, so each config's old 3-seed folder and new 2-seed folder merge into 5 runs.

Seed 13579 spawns in a desert, so it will likely be a hard seed for every config.

**Decision (2026-12-07, 15:35):** at 20 minutes `full` had 0 successes in 36 attempts on seed 13579 (no trees within reach). The user chose to keep the seed and the queue as they are: it is a world we didn't pick, and replacing it after seeing a bad result would be cherry-picking. If it is a floor for every config, report it as a limitation (the agent can't leave a large desert).

**Next:** when it's done, run `python -m eval.analyze` on all folders, add a significance test per config vs `full`, and fill in this section. Meanwhile (analysis only, no code change): measure from the agent logs how often skills are retrieved and how long they are, to explain the skill library's null result.

## 32. 2026-12-07: why the skill library has no effect (analysis only)

New script `eval/skill_usage.py` (`python -m eval.skill_usage`, output `eval/results/analysis/skill_usage.md`). It reads `logs/<run_id>/{attempts.jsonl, llm.jsonl, skills/}` for the 7 experiments of §30 and matches every code-generation call to its attempt (all 2,923 calls matched). It's under eval/, outside the code fingerprint; the queue of §31 kept running. Numbers below are for `full` (3 seeds) unless named.

**Findings:**
1. **The saved skills are tiny.** Mean 2.0 lines; 82% are a single primitive call, e.g. `await craftItem('stick', 8)`. The planner splits each task into one-primitive steps, and a skill is saved per step, so a skill is just that call. The one exception is `ext_no_planner`: with no planner, skills are whole-task programs (6.4 lines, only 17% one call), closer to Voyager's.
2. **They are shown but never called.** 86% of code prompts include a skill, 54% the exact one for the step. The model calls a shown skill function in **0%** of programs: it always writes the primitive call inline.
3. **Without the library the model writes the same code anyway.** On repeat steps (a step type that already succeeded in the run), first attempts reuse the last successful program 57% of the time with the library (`full`) and 47% without it (`no_skill_library`). The code is one line, so the model gets there without help.
4. **No gain in success.** First attempts on repeat steps succeed 61% in `full` vs 67% in `no_skill_library`. In `full`, reused code succeeded only 66% (87–96% in the other configs), but the failures are the world's fault, not the skill's: one seed's table placement was interrupted 9 times by a creeper, and on another there was no free spot to place a furnace (6 times).

**Conclusion for the report:** the skill library is redundant with our design, not broken. Voyager's library stores multi-step programs that make the next task easier. Ours stores one-primitive steps, because the primitives (bot/src/primitives) and the planner's step split already provide the reuse a library would give. This is a design finding: with a planner and strong primitives, a step-level skill library adds nothing. Two experiments could test it (not run): skills saved per task instead of per step, or weaker primitives.

## 33. 2026-12-07: report draft (sections 1–5) and a project-history PDF

- **`docs/report/report.md`:** a draft of sections 1–5 of `docs/report/outline.md` (introduction, related work, method, the two extensions, experimental setup). The method and setup were checked against the code and configs. Sections 6–7 wait for the 5-seed results (§31). Open items are marked **[TODO]**: author names, whether to cite the other Minecraft agents (MineDojo, DEPS, GITM), checking every reference, and the significance tests.
- **`docs/report/project_history.pdf`** (7 pages): how the project developed, in six phases from 2026-11-18 to now, with the main change and result of each. It includes a chart of the `full` system across its five versions (tasks, success rate, deaths, timeouts) and a chart of the 3-seed ablations. It is made by `docs/report/build_history_pdf.py` from `eval/results/` and this changelog. That script needs reportlab and matplotlib, which are not in `.venv` (the agent doesn't need them); the script's docstring says how to run it.

## 34. 2026-12-08: two `no_self_correction` runs hit the time limit; reruns queued

The §31 queue's `no_self_correction` runs on seeds 13579 and 97531 (`eval/results/20261208-032423_no_self_correction`) were stopped by the 90 min limit at 140 and 108 attempts, not the budget of 150 (`eval.analyze` warns about it). Without self-correction the agent tries many more tasks, so it makes ~300 LLM calls per run (vs ~215), and both new seeds are deserts, where walking is slow. Those runs got fewer attempts than the other configs, so the comparison is unfair.

**Fix (user's decision):** rerun the 2 seeds with `--max-minutes 150`, same frozen code. A detached waiter (log `queue-20261208-rerun.log`) starts it when the §31 queue ends (~14:00), ~3 h. When done, rename `20261208-032423_no_self_correction` to `superseded-20261208-032423_no_self_correction` so the analysis uses the reruns.

**Result (2026-12-08 15:13):** reruns done, both stopped by "no tasks left", not the limit: seed 13579 13/56 tasks in 119 attempts (62 min, same 13 tasks as the time-limited run), seed 97531 7/57 tasks in 135 attempts (104 min, so the 90 min limit really did cut it short). The old folder is now `superseded-20261208-032423_no_self_correction`. The time-limit fix moved its 5-seed mean from 14.2 to 15.0 tasks.

## 35. 2026-12-08: final 5-seed analysis and significance tests

All 40 runs (8 configs × 5 seeds) are done. `python -m eval.analyze` on the 15 folders (the `full` 3-seed run `20261203-184859_full` plus `20261207-150926_full` for the 2 new seeds, and both folders of every other config) wrote `eval/results/analysis-final/` (the §30 3-seed analysis stays in `eval/results/analysis/`). The folder list is in `eval/skill_usage.py`'s DEFAULT.

**New script `eval/significance.py`** (`python -m eval.significance`, output `analysis-final/significance.md`): exact two-sided tests of each config vs `full`, with no scipy. Mann–Whitney U by enumerating all 252 splits, and a paired sign-flip permutation test with runs paired by seed (32 patterns; its smallest p with 5 seeds is 0.0625, so it's a consistency check, reported with how many seeds go each way).

| Config | Tasks (5 seeds) | Success | Tasks, 3 original seeds | Tasks, 2 desert seeds | Seeds worse than full (tasks) |
|---|---|---|---|---|---|
| full | 15.4 | 56% | 21.7 | 6.0 | – |
| baseline | 10.4 | 28% | 13.7 | 5.5 | 4/5 |
| no_curriculum | 9.8 | 53% | 15.3 | 1.5 | 3/5 (1 tie) |
| no_self_correction | 15.0 | 31% | 18.3 | 10.0 | 3/5 |
| no_skill_library | 14.2 | 57% | 21.0 | 4.0 | 3/5 |
| ext_no_body | 12.6 | 43% | 20.3 | 1.0 | 3/5 |
| ext_no_planner | 6.4 | 26% | 8.7 | 3.0 | 4/5 |
| ext_no_body_20s | 14.4 | 45% | 18.0 | 9.0 | 3/5 |

**Findings:**
1. **No difference is significant at p < 0.05.** The smallest are ext_no_planner (tasks MW p = 0.20; deaths 4.2 vs 1.4, MW p = 0.056; unique items lower on 5/5 seeds) and baseline / no_self_correction (success rate 28% / 31% vs 56%, MW p = 0.15, worse on 4/5 seeds). With 5 runs per config and the seed effect this large, only very big effects could reach significance; the report must say "consistent direction" rather than "significant".
2. **The world seed matters more than any component.** `full` gets 21.7 tasks on the 3 original seeds and 6.0 on the 2 deserts (0 on 13579). Deserts have no trees near spawn, so the whole tech tree stalls at the first step.
3. **The ranking on the original seeds (§30) mostly holds:** the planner matters most, then self-correction (on success rate; without it the agent tries more tasks and ends with similar task counts but fails twice as often), then the curriculum. The skill library still shows nothing (re-run of §32 on all 40 runs: 0% of programs call a shown skill).
4. **The body (ext A):** ext_no_body is close to full on the original seeds (20.3 vs 21.7) but collapses in the desert (1.0 vs 6.0); ext_no_body_20s does better in the desert (9.0) but worse on the original seeds (18.0) and has the most timeouts (30.6). Deaths are higher without the body (3.2 and 4.0 vs 1.4) on 3/5 seeds, not significant.

Next: report sections 6–7 from these numbers, and rebuild the history PDF.

## 36. 2026-12-08: report sections 6–7, and the history PDF rebuilt with the final numbers

- **`docs/report/report.md`** now has sections 6 (results and ablations) and 7 (limitations and future work), written from `eval/results/analysis-final/` (§35):
  - 6.1 main results and per-seed tasks; 6.2 significance (exact tests, none at p < 0.05, stated as consistent directions).
  - 6.3 the world matters more than any component (original vs desert seeds). On seed 13579, `full` spent 51 attempts on oak logs and 29 on a crafting table. `no_self_correction` got past the wood step by trying "obtain 4 jungle_log". Design weakness: the curriculum and planner name `oak_log` and don't switch woods.
  - 6.4 each component (planner > self-correction > curriculum; skill library none, with the §32 explanation re-run on all 40 runs; body: fewer deaths, robust in the desert, not more tasks on easy worlds); 6.5 cost.
  - 7: limitations (n = 5, unbalanced seeds, two fingerprints, the time-limit reruns, the baseline keeps both extensions, one model) and future work (more runs, any-wood, a give-up rule, task-level skills, a larger model).
  - Resolved TODOs: the 90-min limit for the new seeds (5.2) and the significance tests (5.4). Still open: authors, other Minecraft agents in related work, the reference check.
- **`docs/report/project_history.pdf`** (now 8 pages): new phase 7 "Five seeds" with the 5-seed ablation chart (8 configs), a table of tasks on original vs desert seeds, and the findings; summary, phase table, lessons (+2: seeds aren't interchangeable; report directions honestly) and dates updated. The phase 6 page keeps the 3-seed chart, as history. `build_history_pdf.py` now has `EXPS_3` and `EXPS_5` folder lists.

## 37. 2026-12-08: Windows setup guide (WSL2), docs only

New `docs/setup_windows_wsl.md`, linked from the README. The project runs on Windows inside WSL2 (Ubuntu 24.04) with no code changes. Native Windows isn't supported: bash scripts, `.venv/bin/python`, `pkill`, SIGTERM.

The guide covers:
- `.wslconfig` memory, systemd, and keeping the repo in the Linux filesystem.
- The apt equivalents of `setup_fedora.sh`: Java 21, Node 22 from NodeSource, Python 3.14 from deadsnakes. Node matters because `agent/codegen/checks.py` silently skips `node --check` without it.
- Docker Engine inside Ubuntu (Docker Desktop as an untested alternative: its `host.docker.internal` points at Windows).
- Ollama inside Ubuntu on the GPU through the Windows driver; the server jar and `.env`; a 5-attempt smoke test.
- Long-run caveats: sleep, closing the last WSL window, Windows Update.

Not tested on a Windows machine yet.

## 38. 2026-12-08: a proper .gitignore and a rewritten README

- **`.gitignore` rewritten, by section** (secrets, server, run output, skill library, Python, Node, editors and OS, Claude Code local settings).
  - **Behaviour change:** `eval/results/` is now **tracked** (4 MB), except the smoke tests (`test-*`, `analysis-test`), because the report's numbers come from it.
  - `logs/` (160 MB) stays ignored; archive it separately, since `eval.analyze` needs it to recompute.
  - `server/` is ignored except its README; `skills/library/` except `index.json`; root `*.log` files (run consoles) are ignored.
  - `full.log`, which was staged by mistake, was unstaged (`git rm --cached`; the file is still on disk).
- **`README.md` rewritten:** what the project is, the 5-seed results table and key findings, how it works (a diagram plus the two extensions), the repository layout, requirements, setup (Fedora and the WSL guide), running experiments, queues and analysis, and the reproducibility rules (fixed settings, code fingerprint, changelog). The old "add your API key" line was dropped: the model is local, and `LLM_API_KEY` isn't used by the code.

## 39. 2026-12-08: `.env.example` tidied

It now lists only what the code reads from `.env`, each with a comment: `LOCAL_MODEL_URL`, `DEV_MODEL` (a fallback when the experiment config sets no `model:`), `MC_PORT` and `BOT_BRIDGE_PORT` (with why the dev laptop uses 3100).

Removed:
- `LLM_API_KEY` and `EVAL_MODEL`: nothing reads them.
- `MC_HOST`: the bot doesn't load `.env`, and `start_bot.sh` always passes `host.docker.internal`.

`BODY_DEBUG` and `MC_HOST` are now described in a comment as shell variables. Existing `.env` files keep working; the extra keys are just ignored.

## 40. 2026-12-11: far fewer LLM calls (step templates)

**Why.** Every program, including every retry of a search, was written by the model: ~218 calls and ~440,000 prompt tokens per `full` run (mean of the 13 recorded runs). The planner's steps already say exactly what to do, so the code was nearly always the same one-liner (§32). Most failed programs were searches that hadn't found the block or mob yet, and each retry was another call.

**What changed** (all off unless a config turns it on, so the 8 reported configs behave as before; the code fingerprint does change):
- **`use_step_templates`:** `agent/codegen/templates.py` builds the program for a mine, craft, smelt, place or kill step. The LLM is asked only after 2 template programs failed for a reason it might fix. It is not asked about:
  - a search that found nothing: the next program searches on, in an outward spiral;
  - partial progress: the next program asks only for what is still missing;
  - an emergency stop by the body: the same program runs again, as before;
  - a missing ingredient or broken tool: the step ends and the planner makes a new plan.
- **`curriculum: tech_tree`:** the next unfinished item of the tech tree, in order. The LLM is asked only once the tree has nothing left.
- **`num_ctx`, `num_predict`, `keep_alive`** can be set in a config.
- **`configs/experiments/efficient.yaml`:** the above plus `planner: recipe` and no skill library. Running `agent.main` **without `--config`** now uses the same settings.

A template program uses one attempt of the budget, like a generated one. `attempts.jsonl` says where each program came from (`source`), and `summary.json` counts them (`programs`).

**Result so far: simulated only.** In a stand-in for the game (made-up failure rates: 55% of searches miss, 10% of crafts fail) both configs did the same 24 tasks in 81 programs; `full` made 131 LLM calls, `efficient` 3. The real number will be higher, since real failures are more varied. **Not yet run in Minecraft:** task success and deaths need comparing with `full` on the 5 seeds.


## 41. 2026-12-12: tested in real Minecraft on Windows, and what that fixed

§40 was only simulated. This runs it in the game: Mojang's 1.21.1 server, the bot in its Docker sandbox, the agent, and `qwen3.5:4b` in Ollama, on a Windows laptop (RTX 5060 8 GB, 16 GB RAM), with no WSL. Every run used the `efficient` settings (§40) and 150 programs on a fresh world. Each fix below came from watching a run fail.

**Running it on Windows: `scripts/play.py`.** It starts the server (with the Java 21 the Minecraft launcher installed), the bot sandbox and the agent, and stops them at the end. Each world gets its own folder, ports and container, so several can run at once. `--mc-version 1.21.11` runs a newer version, which a TLauncher client can join (`localhost:25575`).
- **Fix:** `bot/src/index.js` read `configs/game.yaml` line by line on `\n`. In a Windows checkout the lines end in `\r\n`, so the version became `"1.21.1"   # comment` and the bot couldn't connect ("unsupported protocol version"). It now splits on `\r?\n`.

**The model's help as a JSON list of actions (`llm_output: actions`, `agent/codegen/actions.py`).** When a template keeps failing, the model picks one or two actions (mine, craft, smelt, place, kill, explore) instead of writing JavaScript. Ollama holds the reply to a JSON schema, names are checked against the game data (nothing the model writes becomes code), and the step's own template runs after them.
- Measured on `qwen3.5:4b` (6 failure cases): prompt 1,845 to 334 tokens, reply 72 to 50 tokens, 3.6 to 3.1 s per call. The model is mostly a fixed per-call cost, so 6 times less prompt saves only ~15% of the time; the gain is in calling it less often.

**Fewer calls still.** These were counted as template failures, which sent them to the LLM, whose answer was always "explore" (once it sent a bot from y 111 up to the surface while it looked for coal):
- a search that ran out of time but covered new ground;
- an emergency stop by the body, such as a creeper coming back again and again;
- digging cut short ("Digging aborted"), or an animal that outran the bot.

**Mining (`bot/src/primitives/index.js`).** Ore searches are most of a run's time.
- Direct 1x2 tunnelling instead of a pathfinder plan for every stretch. It falls back to the pathfinder for anything but plain rock: a drop, water or lava nearby, sand or gravel.
- Before going underground for ore, the bot packs 3 stone pickaxes and 8 logs (`curriculum.KIT`). In the first run its only pickaxe wore out 40 blocks down, with no wood, and it never got out.
- A pickaxe that wears out underground is replaced on the spot. Without one it stops, and the planner makes a new plan.
- The last 40 uses of an iron pickaxe are kept for ores a stone pickaxe can't mine. Before, it was worn out on stone and another had to be made for diamonds.
- When climbing out is blocked by water, it moves 5 blocks sideways and tries again (twice at most). With sand or gravel overhead it walks out instead, because climbing next to it kept a desert bot "climbing" for 80 programs. When digging down is blocked, it moves 8 blocks.
- A crafting table 8+ blocks away and 3+ up or down: with planks to spare it places a new one where it is. Walking back out of a pit timed out 4 programs in a row.
- It stops for coal in the tunnel walls only while it has less than 16 (iron is always taken).
- It no longer stops for copper or lapis seen in the tunnel walls, and walks over drops every 4 blocks instead of after each one.
- Diamonds are searched for at y −56 to −50 (was −58 to −52), above the lava lakes.

**Seeing (`bot/src/perception.js`).** The bot only knew blocks within 24 blocks. A horizon scan now casts 288 rays out to 96 blocks every 2 s and remembers the first block each one hits, if it is a log or leaves. That is only what is in plain sight, so still no x-ray. The wood template walks to trees (or leaves) it saw far away. Before, it walked past a forest 30 blocks off its path on desert seed 13579.

**Memory.** When the bot's block memory was full (300,000 blocks) it stopped remembering anything new. On long runs, a crafting table it had just placed was then "not there". It now forgets the farthest quarter instead, never crafting tables or furnaces.

**Any wood, any meat.** In `curriculum: tech_tree` mode, "4 oak_log" is done with 4 logs of any wood, and the wood template takes any tree. It had chopped jungle logs and still failed the task. A food task's hunt takes any meat animal: a jungle has no cows. Your report names this weakness (§36, "the curriculum and planner name oak_log").

**Staying alive (`bot/src/body.js`, `agent/main.py`).**
- The body's emergency sprint never runs into lava or off a drop: it turns, or lets the pathfinder plan. It backs off from a fight next to lava. A zombie had knocked it into lava.
- A mob the body had given up chasing counts again when it is hurting the bot. A drowned killed it from 14 health while it stood still.
- In the efficient mode, a bot that is still weak after trying to heal (nothing to eat) waits for day before surface work, also between programs of a step. Twice a starving bot hunted through the night at low health and was shot by a skeleton.

**Results** (real Minecraft, `qwen3.5:4b`, 150 programs; `full` is the reported 5-seed results, with `qwen3:4b-instruct`):

| Seed (spawn) | `full`: tasks, LLM calls | `efficient`, real MC: tasks | programs | LLM calls | deaths | best item |
|---|---|---|---|---|---|---|
| 12345 (dark forest) | 23/28, 220 | 35/37 | 150 | 7 | 2 | diamond (program 148) |
| 67890 | 22/34, 234 | 25/31 | 150 | 14 | 0 | iron pickaxe (37), iron armour |
| 24680 | 20/27, 227 | 39/41 | 150 | 15 | 1 | diamond (140) |
| 24680, final code | | 26/29 | 114 (stopped) | 4 | 0 | iron pickaxe (36), iron armour |
| 97531 (desert) | 12/21, 209 | 19/29 | 134 (stopped) | 0 | 0 | iron pickaxe (55), bucket |
| 13579 (desert) | 0/11, 191 | 7/16 | 95 (stopped) | 3 | 3 | stone pickaxe |

The `full` column is the 3-seed / 2-seed reruns in `eval/results/analysis-final/runs.csv`. Prompt tokens per run: `full` 366,000–469,000, `efficient` 0–10,000 (about 50 times fewer). Runs marked "stopped" were cut short to try a fix.

The code changed between these runs (each fix was tried on the next one), so this is not a controlled comparison like §35, and there is only one run per seed. Model calls are low every time: the template programs do the work, and the model is asked about a few unusual failures (or picks tasks once the tech tree is done).

**Still open:** deserts are much better but not solved. On 13579 the unarmed bot was killed by drowned near a river (twice, in daylight) and by zombies at night, and after respawning it starts the search for trees again.

The bot changes (`bot/src/`) and the parsing fix also change what the 8 reported configs would do if run again. Their settings are unchanged, but the code fingerprint is new.


## 42. 2026-12-13: checking §40–41 on Linux, and a controlled `full` vs `efficient` queue

**Why.** The §41 results were measured with a different model (`qwen3.5:4b`), with the code changing between runs, and one run per seed. The `bot/src` fixes also change what `full` does, so the reported `full` runs (code `5d25f973fde7`) can't be compared with `efficient` on the new code.

**Quick check (Fedora, `qwen3:4b-instruct`, image rebuilt).**
- `efficient`, seed 12345, budget 20 (`eval/results/smoke-20261213_efficient`): 11/11 tasks (up to a stone pickaxe, 3 spare stone pickaxes, a furnace), 20/20 programs from templates, 0 LLM calls, 2.8 min, no errors or deaths.
- The model's JSON-actions path, tried by hand on 3 made-up failures (no coal to smelt, no cobblestone for a stone pickaxe, a failed place while mining iron): every reply was valid JSON and compiled (~250 prompt and ~24 reply tokens per call). But all three answers were "explore", even where "mine cobblestone" was the obvious fix. In this mode the templates do the work, and the model adds little.
- 102 tests pass.

**Queue started 14:39** (`queue-20261213.log`, code `df7f170999d4`, commit dc25f1f): `full` then `efficient`, seeds 12345, 67890, 24680, 13579, 97531, budget 150, 90 min per run, both with `qwen3:4b-instruct`. Both configs run the same code, so the difference between them is the templates, the tech-tree curriculum, the JSON actions and the skill library being off. Results: `eval/results/20261213-*_full` and `eval/results/20261213-*_efficient`. Code frozen until it finishes.

**Interrupted 15:26:** the laptop's battery ran out (no clean shutdown in the journal; 4% on reboot). The queue died 47 min into run 1/5 (`full`, seed 12345, 13 successes so far), so `eval/results/20261213-143912_full` is incomplete and must not be analysed. The §44 UI work had finished (15:17) and is intact; 118 tests pass after the reboot. Restart the queue only with the charger plugged in.

**Restarted 15:47** (charger plugged in): the partial folder is now `eval/results/superseded-20261213-143912_full`; Ollama started by hand (`~/ollama.log`); same command, same code `df7f170999d4`. Log `queue-20261213b.log`, results `eval/results/20261213-154740_full` then `…_efficient`. Ends by about 07:00 on 2026-12-14 at most (10 runs × 90 min).


## 43. 2026-12-13: a page for telling the bot what to do (`ui/`)

**Why.** To give the bot commands like "go mine diamonds" by hand, not only through the curriculum or `--task "1 diamond"`.

**What.** `.venv/bin/python -m ui.server`, then http://127.0.0.1:8765:
- **Start/Stop world:** pick a seed (and "fresh world"). It uses `scripts/play.py`'s world setup, so it gets its own ports (25575, bridge 3055), world folder and container (`craftmind-bot-play-3055`), the same Docker sandbox, and never touches the experiment runner's server or bot.
- **Commands:** `ui/commands.py` reads what you type into one "obtain N item" task. Simple rules first (plurals, numbers like "a stack of", "mine iron" → raw_iron, "smelt iron" → iron_ingot, "wood" → oak_log, ore → its drop); anything else goes to the model, held to a JSON schema. The item must be in the game data either way. You see the task (count, item, budget, efficient/full) and can change it before Go.
- **Running:** `agent.main --task "<count> <item>" --budget <n>` with the efficient (default) or full config; logs in `logs/ui-*`. The page streams the agent's output and shows health, food, position, biome, held item and inventory every 3 s. Stop asks the agent to finish its current program (SIGTERM, as the runner's time limit does); a second press kills it.
- Only listens on 127.0.0.1, one task at a time.

`scripts/play.py`: its server and bot setup moved into a `World` class (start/stop/env) so the page can reuse it. The CLI works as before.

Nothing in `agent/` or `bot/src` changed, so the code fingerprint (and the §42 queue) are unaffected. 16 new tests (`tests/test_ui.py`): the command rules, the model fallback (an answer that isn't an item is refused), and the HTTP API without a world. 118 tests pass. Checked in the browser without a world. **Not yet tried with a live world:** that waits until the §42 queue is done, so it doesn't compete with the queue's runs for CPU.


## 44. 2026-12-13: command UI redesign

**Why.** The first page (§43) worked but looked like a developer prototype: a log panel, an empty side panel, and a dash for an empty inventory. The user asked for a full redesign as a polished interface for an agent in a Minecraft world, using only real data.

**What the page is now** (`ui/index.html`, one file, no build step):
- **Top bar:** brand mark, and a connection pill whose states (offline, connecting, online, running, bot stopped) all come from `/api/state`. While a world runs, the seed and version are shown in place of the seed controls. Start world turns into Stop world.
- **Conversation:** your command, then CraftMind's reply with the task it read (with the item's sprite) and a confirm form (count, item, budget, mode). After Go, the same message turns into a run card built from the agent's real output (`plan:`, `- step`, `replan:`, `rest (...)`, `=> SUCCESS/FAILED`, `Done:`). It shows a checklist of steps (done, running, re-planned, skipped), each with its item sprite; rests and new skills where they happened; the result with the agent's own program count and time; and the raw lines under "Technical details". The composer has suggestions; Enter sends, Shift+Enter makes a new line. A reloaded page rebuilds the conversation from the server's event backlog.
- **Surroundings:** a top-down map drawn from `/observe`. It shows chunk lines, the bot's trail, mobs (hostile, animal, player), dropped items as their sprites, and crafting tables and furnaces (pointed to from the edge when off the map). Designed states for an offline world, a world starting (with the server's progress messages) and a failed start. Under the map is the session history; click a task to scroll to it.
- **Status panel:** health and hunger as the game's own heart and hunger icons, the activity (current step and how long it has been running), position, biome, time of day on the game's clock item (the right one of its 64 frames), dimension, held item, and a 9-column inventory with sprites, counts, the held item outlined, and tooltips.
- **Layouts:** three columns at 1280 px and wider; from 900 to 1279 px, chat plus a side column (map, then status, then history); below 900 px, Chat, World and Bot tabs.
- Motion only where something changes: messages and steps come in, bars and numbers ease to new values, the map glides to the new position, and changed hearts pop. Everything respects reduced motion.

**Assets:** Minecraft's textures come from the bot's own `prismarine-viewer` dependency (1.21.1: items, blocks, HUD sprites); nothing is downloaded. The fonts Geist and IBM Plex Mono (OFL, from their official GitHub releases, about 170 KB, with licences) are in `ui/fonts`, with the user's OK.

**Server (`ui/server.py`), additions only:** `/tex/item/<name>.png` (an item sprite, else its block's face) and `/tex/hud/<name>.png` (names checked against `[a-z0-9_]`), and `/fonts/*.woff2`. `/api/run` also takes the typed `text` and sends it to the page as a `command` event. No endpoint changed.

**Process:** the impeccable design skill (PRODUCT.md, direction brief in `.impeccable/surfaces/`, quality checklist, detector, independent finish review). The review found 8 fixes, all applied: durations from the agent's own numbers (the browser's clock gave 0 s), a clipped status pill on phones, an off-palette tooltip, map labels under the vignette, the composer misaligned on phones, the vitals below the fold on tablets, raw item names in steps, and a repeated rest reason. My own checks found 3 more: a CSS rule overriding `hidden`, the page instead of the chat scrolling on phones (so the chat didn't follow new messages), and confirm fields too tall on phones.

**Tested:** 118 tests pass. The page was checked in the browser at 1440, 900, 820 and 390 px. Since no world can run while the §42 queue does, a run and an observation were fed to the page in a test tab only, in the agent's real output format; nothing like that is in the page. **Not yet tried with a live world.**


## 45. 2026-12-13: command UI, refinement pass 2

**Why.** The user liked the §44 direction but found the page empty and static. At 1920 px the conversation was a 1200 px column holding a 720 px thread, the map was a 400 px square, and the bot panel was cramped. They asked for a refinement, not a restart: new proportions, a compact empty state, the world as a visual feature, readable telemetry, a tighter inventory, clearer type, and restrained motion, with no invented data. (The two screenshots they attached were of other products, a hosting panel's world map and a chat app, so the live page was the reference.)

**What changed (`ui/index.html`; `DESIGN.md` updated to match):**
- **Proportions:** columns are `minmax(520px, 1fr) | clamp(340px, 25vw, 500px) | clamp(300px, 19.5vw, 380px)`, about 56 / 25 / 19% at 1920 px. The thread and composer are 800 px wide.
- **Empty conversation:** a compact start in place of the large welcome. It has a wood → stone → iron → diamond "tech ladder" of the game's own sprites, the greeting, the three steps in a row, and "Try one": six example commands, each showing what `ui/commands.py`'s rules read it as (checked with `parse_rules`: "Gather wood" → 8 oak log, …). The composer's chips stay hidden until the first message.
- **Conversation:** CraftMind's messages have an avatar (the brand block). The run card shows "n of m steps" and a 2 px progress bar under its head (moss, red on failure, sand when stopped), counted from the agent's own `- step` lines.
- **World column:** a head with a live tag and a Near / Area / Wide range control (12, 24 or 48 blocks). While a world runs, the map grows to fill the column; offline it's a fixed 360 px. The map now shows chunk coordinates on its edges, a dashed ring at 16 blocks (how far the bot observes), the nearest seen ore and log blocks as their textures (from `nearby_blocks`), red halos and labels on hostile mobs, a scale that follows the range, and the legend on the map. A new "Seen nearby" list shows the blocks the bot has seen within 16 blocks, ores and logs first. The observation has no terrain grid or screenshots, so there is no terrain view: everything drawn comes from `/observe`.
- **Bot panel:** health and hunger values in 20 px mono, with the sprites at 20 px. A "Now" block shows the state, the time on the current step, the step, the task, and a steps meter. X, Y and Z are three readouts. An "In hand" well shows the held item. The inventory shows only as many 9-slot rows as it needs; empty slots recede, and a slot whose count changed flashes once.
- **Motion:** the step progress bars ease, the map's size eases when a world starts or stops, the inventory flashes on change, and messages enter a little more slowly. All of it is off under reduced motion.

**Tested:** 118 tests pass. Checked in a headless browser at 1920×1080, 1440×900, 1024×768 and 390×844 (Chat, World and Bot tabs), offline, running, done and confirm states. As in §44, a run and an observation were fed to a test tab in the agent's real output format; the page contains no such data. Fixed during the checks: the example rows inherited the step-list styles, an empty "Now" printed `null`, the step count wrapped, the legend covered the scale and too much of the tablet map, and the run header was cramped on phones. **Still not tried with a live world** (the §42 queue is running).


## 46. 2026-12-13: command UI as a map-centred control centre (terrain, click-to-walk, task queue)

**Why.** The user asked for a full product redesign: a three-panel command centre with a large, live, interactive map of the real world as the centrepiece; chat on the left as the main way to give and follow tasks; vitals on the right. The map should support click-to-navigate, and chat and map should work together. No fake data, and no static or generated pictures in place of the world.

**Audit first: what the backend could and couldn't do.** The page had no terrain renderer (the old map drew only `/observe` data on a dark grid). The bot's observation has no terrain, facing, armour, oxygen or XP, and nothing reports the pathfinder's route. But (1) the play world's region files are on disk and the page's server owns the Minecraft server's stdin (it can `save-all`), and (2) the bridge's `/execute` runs the bot's own `moveTo(x, y, z)` (pathfinder). So terrain and walking could be built for real without touching `bot/src`, which stays frozen while the §42 queue runs.

**New: `ui/terrain.py`** (standard library only). It reads Anvil region files (NBT, zlib, packed long arrays). For each column it takes the top block from the `MOTION_BLOCKING` heightmap and the water depth from `OCEAN_FLOOR`, and colours the column with Minecraft's map palette. Chunks are cached by region-file mtime, and only saved, fully generated chunks are returned, so unexplored areas stay dark. It can also find the nearest forest, water, sand or snow in the explored area. On the saved world `server/world-seed24680` it read 620 chunks in 1.2 s (7 ms cached).

**Server (`ui/server.py`), additions:**
- `POST /api/terrain` returns the chunks in a box that the page doesn't already have, and asks the server to `save-all` at most every 20 s. `GET /api/column` returns one column.
- `POST /api/navigate` and `/api/navigate/cancel` run a walk: `moveTo(x, y, z, 2)` through `/execute`, 20 s per program, repeated until the bot is within 3 blocks. A walk fails, with the reason, if the pathfinder finds no way, the bot dies, it stops getting closer three times in a row, or 15 minutes pass. Cancel takes effect after the current 20 s move. Progress (distance, position) goes to the page as `nav` events. Nothing reports success unless the bot is really there.
- A **task queue**: while the bot is busy (agent task or walk), new tasks wait their turn and start when the current one ends. `POST /api/queue/remove` takes one off. Stopping the world clears the queue.
- **Home and waypoints** are saved per world in `logs/ui-places.json` (`GET/POST /api/places`).
- `/api/parse` now returns `{"tasks": [...]}`. `ui/commands.py` reads movement: coordinates ("go to 120 64 -30", or "walk to 10 -20", which takes y from the terrain), "return to base" / "go home", "go to the forest / lake / beach / snow" (the nearest one in the explored map), and saved waypoint names. It splits "gather 16 oak logs and return to base" into two tasks. Requests it can't do ("find a village", "explore the area") get a clear refusal that says what it can do, instead of a guess.

**Page (`ui/index.html`, rewritten around the map):**
- **Layout:** chat about 25%, map about 57%, bot about 18% at 1920 px. From 900 to 1279 px the bot panel slides in (with a health and hunger chip on the map); below 900 px there are Map, Chat and Bot tabs.
- **Map:** the real terrain, shaded like the in-game map. Drag to pan, wheel or +/− to zoom around the cursor, arrow keys, Near/Area/Wide, Follow the bot, and a layers panel (mobs, items, ores, stations, places, trail, grid). There's a hover readout with x, z, y and the top block, and chunk coordinates on the edges. The bot has a heading wedge worked out from its movement (labelled as such). Clicking a block opens actions: Navigate here (or "Queue a walk here"), Save as waypoint, Set as home, Delete waypoint. These are disabled with a reason on unexplored blocks. A walk shows its target flag and a straight dashed line, labelled as straight because the real route isn't reported.
- **Chat:** the confirm card handles several tasks (a walk shows its target and "Show on map", and a chat walk previews its target on the map). Task cards (get and walk) collapse and show states (Planning, Running, Stopping, Done, Arrived, Failed, Cancelled, Queued), progress bars, and timers. A Tasks drawer shows Now, Queued and Finished. Walk cards show the target, distance and moves, and have Cancel and Show on map.
- **Bot panel:** World and Bot connection status (Bot shows "Not responding" if `/observe` fails or is more than 10 s old), plus the vitals, Now, Position, Inventory and Seen nearby from §45.
- **Motion:** the camera glides, the target ring breathes while a walk is live, the drawer and cards expand and collapse, panels and toasts come in, and progress bars ease. All of it is off under reduced motion, and the map redraws only when something changes.

**Missing integrations (they would need `bot/src` changes, frozen while experiments run):**
- facing direction (yaw) in `/observe`
- the pathfinder's planned route
- armour, oxygen and XP in `/observe`
- a way to interrupt a running program from outside (so cancelling a walk waits for the current 20 s move)
- "paused" tasks: the agent can't pause; there is only stop

Searching for villages or structures, or exploring, is not something the agent does.

**Tested:** 133 tests pass, 15 of them new: movement parsing and splitting; the API without a world; a region file the test builds itself (terrain colours, columns, unexplored chunks, already-known chunks skipped); walks against a fake bridge (arrives, "No path" reported, stuck reported); and the queue. Checked in a headless browser at 1920, 1440, 1100 and 390 px with no console errors: offline, a run, a queued walk that starts when the run finishes, a map selection, the Wide range and the layers panel, the slide-in bot panel, and the phone tabs. As before, the running states were fed to a test tab; its terrain came from the saved experiment world `world-seed24680` through a test-only helper (`logs/ui-dev/terrain_fixture.py`, not part of the page). Fixed during the checks: `null` printed in the Tasks label and the block panel, a grid that looked like graph paper at Area, labels clipped at the map's edge, and pointer capture failing on synthetic clicks. **Not yet tried with a live world:** that waits for the §42 queue (still running), and needs Docker, the bot and the play server.


## 47. 2026-12-13: Forest & Emerald visual identity

**Why.** The user found the §46 command centre too much like a generic grey developer dashboard. They asked for a premium visual identity, "Forest & Emerald": forest-green surfaces, emerald, teal and amber accents with one meaning each, real Minecraft assets and restrained pixel details, and better motion. The layout, the real data and every working feature had to stay. Three generated concept images were given as inspiration only. They show things the backend doesn't report (facing, armour, day count, structures), and none of that was copied.

**Audit.** The bot's `prismarine-viewer` package ships the HUD sprites (hearts, hunger, and armour, air and XP too), item and block textures, and the mobs' own skins (`entity/`). Telemetry is unchanged since §46: `/observe` still has no armour, oxygen, XP or facing, so those sprites aren't shown (a missing integration, as listed in §46).

**What changed.**
- **Tokens** (`ui/index.html`; `DESIGN.md` Colors replaced): the palette from the brief, adjusted for contrast (tertiary text raised to `#8a978a` so small labels pass 4.5:1 on the panels). One meaning per accent: emerald for running, teal for planning and walking, amber for waiting, home and targets, moss for done, the primary action and the bot, red for failure, grey for cancelled. Every colour hard-coded in the canvas moved too.
- **Frame:** the three panes are framed panels (12 px corners, 8 px apart) on the forest ground. A 3 px strip of the grass block's own texture runs under the top bar; that's the one block motif in the chrome. Offline, the map shows the moss block texture, dimmed under a vignette (no fake terrain), behind the start panel.
- **Game sprites as section icons:** a book and quill (Conversation), a filled map (World), an armour stand (Bot), a compass (Position), a bundle (Inventory), a spyglass (Seen nearby), the live clock (Now), a sapling (Biome), and grass, netherrack or end stone for the real dimension. Inventory slots and the in-hand well are bevelled like the game's (dark top-left edge, light bottom-right).
- **Chat:** CraftMind's replies sit in emerald-tinted bubbles. Running cards get an emerald border and glow ring (teal for walks), queued cards a dashed border, and every state pill uses its semantic colour. The "Try one" rows are filled surfaces with larger sprites.
- **Map:**
  - Mobs are drawn as their real faces, cut from their skins (zombie, husk, drowned, skeleton, stray, creeper, spider, cave spider, enderman, cow, pig, sheep, chicken; others stay dots), framed red for hostile and light for animals.
  - The bot is an emerald arrow along its heading (a diamond before it has moved), in a ring, and it eases between observations instead of jumping.
  - Home is an amber tile, a walk's target an amber pin with a breathing ring, waypoints teal diamonds, and the route line teal and marching (it's still a straight line, labelled as such).
  - Picking a block sends out a ripple.
  - A map key along the bottom; the top-left readout shows the bot's x, y, z and biome, or the pointer's while it hovers; a north chip; a "Click the map to pick a spot" hint until the first pick.
  - The terrain wash is lighter (8%), so the real terrain is more vivid.
- **Server:** `/tex/entity/<name>.png` serves mob skins, with names checked so nothing outside the texture folder can be read.

**Tested:** 134 tests pass (new: the texture routes refuse paths outside the texture folder). Checked in a headless browser at 1920, 1180 and 390 px, offline and live, with no console errors. As in §46, the live states were fed to a test tab, with terrain from the saved experiment world through the test-only helper, which is stopped again. Fixed during the checks: the target's and home's labels stacked up when walking home, the north chip collided with edge labels, and the bot's connection label wrapped. **Still not tried with a live world** (the §42 queue is running).


## 48. 2026-12-13: the bot reports facing, armour, air, XP and the day; structures from the server

**Why.** The user asked for the missing integrations listed in §46–47: armour, the day count, and structures ("from a seed map"), plus whatever else is needed.

**How, given the running queue.** `bot/src` is part of the experiment fingerprint (`eval/run_experiment.py`, `code_fingerprint`), and the `efficient` half of the §42 queue hasn't started yet. Editing `bot/src` in place would give it a different fingerprint from `full`. So the bot changes are on the branch **`bot-status`** in a separate git worktree (`../craftmind-bot-status`, commits `2bbd689` and `c7315b1`), to be merged, and the bot image rebuilt, after the queue finishes. The page works with either bot: with the old one, these rows stay hidden and a short note says why.

**Bot (branch `bot-status`):**
- New `GET /status` (`bot/src/status.js`): yaw and pitch, armour points (vanilla values per piece) and the pieces worn, oxygen (0–20), XP (level, points, progress), the day (`bot.time.day`), time of day, game mode and username. It is a separate endpoint on purpose: `/observe` is unchanged, so the agent's prompts and the verifier see exactly what they did in the 40 reported runs.
- New primitive `moveToXZ(x, z, range)` (mineflayer-pathfinder's `GoalNearXZ`, which the bot already used internally). It walks to a column whose height isn't known, such as a located village hundreds of blocks away. The agent's prompts don't mention it.
- `docs/interface.md` documents both.

**Structures come from the server, not a seed-map library.** A seed-map library (cubiomes) is C code that would need compiling and matching to 1.21.1. The game server already knows where its structures are: the page's server sends `execute at <bot> run locate structure <type>` on the console it owns and reads the answer ("The nearest minecraft:village_plains (#minecraft:village) is at [x, ~, z] (N blocks away)") from the server log. That's the real answer for this seed, measured from the bot. Twelve kinds are supported: village, mineshaft, ruined portal, shipwreck, ocean ruin, desert and jungle temples, igloo, witch hut, pillager outpost, trial chambers and stronghold. Located structures are saved with the world's places.

**Page and server (`ui/`):**
- `/api/status` passes `/status` through. `/api/locate` runs the locate.
- Walks to unexplored spots use `moveToXZ` (refused with a clear reason on a bot without it), and arrival is judged on x and z.
- The parser understands "find a village", "go to the nearest stronghold", "where is the nearest shipwreck"… and makes them a walk you confirm: "the nearest village, 321 blocks away (located by the server)". "Explore" is still refused honestly.
- **Bot panel:** armour as the game's armour icons with points, air bubbles (full and bursting, only when short of air), an XP bar from the game's own sprites with the level, and "Day 4 · 19:12" on the Time row.
- **Map:** the arrow follows the bot's reported yaw (movement is only the fallback). Located structures are drawn as item tiles with a blue frame (a bell for a village, an eye of ender for a stronghold, a cauldron for a witch hut…), pinned to the edge with their distance when off-screen, with their own layer toggle. The layers panel has "Find the nearest" with a structure list.

**Tested:** 135 tests pass. New tests cover structure parsing ("Find food" is still an item), `locate` against a fake server console that answers in the server's log format (found, not found, unknown kind; the exact console command is checked), places keeping located structures, and a walk to an unexplored spot refused on a bot without `moveToXZ`. On the branch, `node --check` passes and `status()` was run on a stand-in bot (iron helmet, diamond chestplate, leather boots: 11 points). The page was checked in a headless browser with a `/status` reply in the bridge's format and one located village (test tab only).

**After the queue finishes:**
1. Merge `bot-status` into master.
2. Rebuild the image (`./scripts/start_bot.sh --build`).
3. Try `/status`, `moveToXZ` and `locate` with a live world.

`locate` itself needs no bot change, but it hasn't run against a real server yet, so the exact wording of its answer is still to be confirmed. The parser accepts both orders of id and tag, and the test uses the 1.21 wording.


## 49. 2026-12-13: "Reveal terrain": the server generates the map ahead of the bot

**Why.** The user asked about making the map more accurate with Chunkbase's seed map. We decided against Chunkbase:
- it has no API (scraping is against its terms)
- it only predicts biomes and structures from the seed, while the map already shows real terrain from the region files and real structures from the server's `locate`
- it would make the page depend on an outside website

What a seed map adds is coverage of unexplored areas, so the page now asks the Minecraft server to generate the real terrain there.

**How (`ui/server.py`, play world only; nothing in `bot/src`).** `POST /api/reveal {x, z, radius}` covers a square of 256, 512 or 768 blocks around the map's centre:
- The square is split into tiles of at most 16 × 16 chunks (`forceload`'s limit of 256).
- Tiles already in the region files are skipped.
- For each tile, the server gets `forceload add`, and the page's server waits for the "Marked … to be force loaded" reply (a refusal such as "Too many chunks" fails the reveal with the server's own words).
- Every 3.5 s it sends `save-all` and counts the tile's chunks in the region files, until all are there (2 minutes at most per tile).
- Then it sends `forceload remove`, which is always sent, even after a refusal or a timeout, so no chunk stays loaded.
- Progress goes to the page as `reveal` events; `/api/reveal/cancel` stops after the current tile, and stopping the world cancels it too.
- Console writes are now serialised (`console_lock`), because save-all, locate and reveal can overlap.

The world generator makes exactly the chunks the bot would later find. The bot learns nothing from it, because its perception is unchanged.

**Page:** "Reveal terrain" in the layers panel (with the size), a progress bar at the top of the map (chunks done out of total, Cancel), a dashed amber outline around the area being generated, and the terrain refreshing every 2.5 s as chunks arrive. Also fixed: a `/status` reply without the bot's fields was shown as "armour 0, level 0" (now it counts as no status), and the Tasks summary no longer wraps.

**Tested:** 136 tests pass. The new test drives a fake server console that answers `forceload` in the server's log format. It checks the tiles sent, that an already generated tile is skipped, that every tile is released (also after a refusal), the progress count, the refusal message, and that an unsupported size is refused. The page was checked in a headless browser with reveal events (test tab only). **Not yet tried on a live server:** the exact reply wording and how long generation takes still need checking once the §42 queue is done.


## 50. 2026-12-13: "Watch in Minecraft" button

**Why.** The user wanted a clear way to see which server to join in Minecraft to watch the bot. The address was only a small "Join localhost:25575" in the top bar, and it was hidden below 1280 px.

**What (`ui/index.html`).** A "Watch in Minecraft" button (spyglass sprite) in the top bar while a world is starting or live; on phones it shows only the icon. It opens a panel with:
- the address (`localhost:<port>`) and a Copy button (it selects the address if the clipboard is blocked)
- the three steps in Minecraft: Java Edition with the world's version, Multiplayer → Direct Connection, Join Server
- the bot's in-game name (from `/status` when the bot reports it, else the default `CraftMindBot`), the seed and the version
- a note: it only works from this computer (the play server listens on 127.0.0.1), and it's in offline mode, so any launcher and name works

Everything comes from `/api/state`. The panel closes on Escape or a click outside. Checked in a headless browser at 1440 and 390 px. 136 tests pass.


## 51. 2026-12-13: first live start found a Linux bug; branch `ui-command-center` for testing on Windows

**The first live start of the page's world failed:** "the bot was not ready within 120 s". `scripts/play.py` set `server-ip=127.0.0.1`, but on Linux the bot's container reaches the host through the docker0 bridge (`host.docker.internal` = 172.17.0.1), so its connection was refused. (It was written on Windows, where Docker Desktop routes to the PC's loopback.) The experiment runner works because its server listens on every interface. That would expose an offline-mode server to the local network, so `play.py` doesn't copy it: `server_host()` returns docker0's address on Linux, which only this PC and its containers can reach, and 127.0.0.1 elsewhere. `World.join_address` gives what to type in Minecraft (`172.17.0.1:25575` on Linux, `localhost:25575` on Windows), and the page shows it: in the Watch panel, the top bar and the "World ready" message (`/api/state` `join`). Not yet retried live.

**The live test then stopped:** with the queue's model server (4.4 GB) and browsers running, only 2.1 GB of memory was free and 6.5 GB of swap was in use. A second world (about 2 GB) would have slowed the queue's runs. The user chose to test on their Windows laptop instead, where there's no queue, so the bot changes can be tested too.

**Branch `ui-command-center`** (pushed to origin): the bot commits from `bot-status` (§48) plus the page work of §43–51, and `docs/ui_windows_test.md`, a hand-off for a Claude session on that laptop (setup, the ten things to test in order, where to look when something breaks). The commit was made in the `../craftmind-bot-status` worktree, so the folder the queue runs from stays on `master` and unchanged (its fingerprint is unaffected). Left out: the queue's results in progress, `skills/library/index.json` (runtime), and the design review screenshots. 136 tests pass on the branch.


## 52. 2026-12-14: first live test of the command page, on Windows

**Why.** §43–51 had never run with a live world. This is the checklist in `docs/ui_windows_test.md`, run on the Windows laptop (Python 3.11.9, Docker Desktop 28.4, the rebuilt `craftmind-sandbox` image with `/status` and `moveToXZ`, seed 12345). Each check went through the page's own API and the page in Chrome. Nothing in `agent/` or `bot/src` changed, and `/observe` is unchanged, so the code fingerprint is the same.

**Results, in the doc's order:**
1. **Start world:** on in 61 s (fresh), 40 s (again). The server listens on 127.0.0.1 and the container reaches it, as expected on Windows. `/api/state` gives `join: localhost:25575`.
2. **Watch in Minecraft:** the address is right; joining from the game and comparing the arrow with F3 was **not done** (the user skipped it).
3. **Map terrain:** filled in from the region files; coast, ocean, dark forest and the bot's arrow drawn as expected.
4. **Bot panel with `/status`:** armour, XP level, day and time, air. `/status` gave `yaw 3.142` at spawn and the arrow pointed south, which matches mineflayer's yaw (π = south). Not compared with F3 in the game.
5. **Click-to-walk:** a forest spot 16 blocks away: arrived in 6 s. The middle of a 13-deep lake: arrived (the bot swims, so that isn't unreachable). A spot in mid-air, and a waypoint on top of an 80-block cliff: both failed with "It stopped getting closer (… blocks away). The way may be blocked." after three stalls. Cancel walk: took effect at the end of the current move, as documented.
6. **Home and waypoints:** "return to base" and "go to lookout" are read by the rules into walks to the saved places; both walks ran.
7. **Queue:** "8 oak log" (Efficient) succeeded in 4 min 52 s (6 programs from templates, 0 LLM calls). A walk home sent 14 s in was queued, started the moment the task ended, and arrived 38 s later.
8. **Structures:** the server's real reply is `The nearest #minecraft:village (minecraft:village_plains) is at [-144, ~, -832] (843 blocks away)`: tag first, id in brackets. `LOCATED` and the name parsing handle that order, so locate works as written. The walk there used `moveToXZ` and made progress (843 → 774 blocks in 90 s) before it was cancelled. It turned up the death bug below.
9. **Reveal terrain (256 × 256):** failed the first time (bug below); after the fix, 1,089 chunks (about 340 new) in 83 s. Reply wordings seen: `Marked 256 chunks in minecraft:overworld from [-10, -2] to [5, 13] to be force loaded`, `Marked chunk [22, 14] …`, `Unmarked …`; all match `added`, and every tile was released.
10. **Stop task** ends the agent at once (exit 1). **Stop world** stops the server, the bot container and both ports in about 3 s.

**Fixed:**
- **A death on a walk wasn't reported.** The bot was killed three times by zombies at night on the way to the village, and the walk carried on. When the body is already fighting, the bridge's error type stays `Interrupted` (not `Death`), and `_walk` treats `Interrupted` like a timeout. Now a walk also fails with "The bot died on the way." when the program's `events` contain a `death` event (the bridge always records one), and this is checked before arrival, so a respawn near the target doesn't count as arriving. (`ui/server.py`; new test case with a fake bridge.)
- **Reveal gave up on the first new tile:** "the server didn't confirm the forceload". `forceload add` loads and generates the whole tile before it replies: the reply came about 20 s after the command, past the 15 s wait. The wait is now 120 s. (`ui/server.py`)
- **Walks under trees aimed at the canopy.** The terrain's height is the `MOTION_BLOCKING` heightmap, which counts leaves, so clicking the forest floor asked the pathfinder for a spot on top of the leaves. Now, with a bot that has `/status` (and so `moveToXZ`), a leaf-topped column has no target height: the walk goes by x and z and the pathfinder finds the ground (tested: arrived under oak leaves in 27 s, at y 61 instead of the canopy's 89). An older bot keeps the old behaviour. The page shows the unknown height as `?` (it printed `null` in the walk and confirm cards, also for structure walks). (`ui/server.py`, `ui/index.html`; new test.)
- **"World ready · seed · join localhost:undefined":** a reloaded page replays the event backlog before `/api/state` has loaded. The address now comes from the server's own `ready: join …` message, and the seed is left out when it isn't known yet. (`ui/index.html`)
- **Stop task said "stopping after the current program (press Stop again …)" on Windows,** where SIGTERM ends the agent at once. On Windows it now says "stopping now (on Windows the agent can't finish its current program first)". (`ui/server.py`, `ui/index.html`)
- **No Java found on a laptop with Feather Client only:** its Java 21 is in `%APPDATA%\.minecraft\jre`, which `find_java()` didn't search (only `runtime`, `JAVA_HOME` and PATH). It now searches both folders. (`scripts/play.py`)

**Noticed, not changed:**
- Before a reveal, counting the chunks already saved took about 30 s for 1,089 chunks on the first run (every chunk's colours are decoded); 6 s once cached.
- At night the bot dies often on long walks; the page can't help with that, but a death is now reported.

137 tests pass (136 + the leaves test; the death case is in an existing test).


## 53. 2026-12-14: predicted terrain from the seed, replaced by the real map as it's saved

**Why.** The user wants the map to appear instantly, with the real terrain filling in over it chunk by chunk. Until now, areas the server hadn't generated were dark, and Reveal terrain takes about 80 s for 256 × 256 blocks.

**Choosing the source.**
- **No hosted API:** there is no seed-map API to call. Chunkbase has none, as already found in §49, and other seed-map sites are web apps only.
- **cubiomespi (PyPI):** downloaded and read but not installed, then rejected:
  - its newest version is 1.20;
  - it gives one point per call, setting up the generator again each time;
  - it has no height;
  - its path to `lib.dll` is hard-coded, so it runs on Windows only;
  - it ships a prebuilt DLL from one author, which can't be checked.
- **Chosen:** cubiomes itself (MIT), the engine those sites use, with an exact `MC_1_21_1`. It is vendored in `third_party/cubiomes/`, pinned to commit `e61f905` and trimmed to the 5 source files and the tables needed (see its README).

**What.**
- **`ui/seedmap/seedmap.c`:** a small program. `seedmap <version> <seed> <x4> <z4> <w> <h>` writes, for each 4-block cell, the biome id and an approximate surface height.
  - The height is the terrain's "depth" climate value, as cubiomes' `mapApproxHeight` uses for 1.18+.
  - The biome is sampled at that height, not at sea level. Biomes have been 3D since 1.18: at y 63 under seed 12345's spawn hill the biome is Lush Caves, not the Dark Forest on top.
  - It is a program, not a library loaded into Python. This laptop's only compiler is a 32-bit MinGW gcc 6.3, which can't build a DLL that 64-bit Python can load, and a separate program works the same on Linux.
- **`scripts/build_seedmap.py`:** builds it into `ui/seedmap/bin/`, which is ignored by git. It uses gcc, cc or clang. Without the program, `/api/state` says `seedmap: false` and the page works as before.
- **`ui/seedmap/__init__.py`:** turns the output into map chunks.
  - Each chunk has 16 cells with the biome, a colour, height and water depth.
  - Colours: each biome gets its usual top block (forest → leaves, desert → sand, snowy slopes → snow…), coloured with the real map's `color_of`.
  - Ground below sea level shows water (ice on frozen seas).
  - The work is done in 8 × 8-chunk tiles, several at once, and cached (256 tiles, about 50 MB at most).
  - The biome id table is checked against cubiomes' enum by a test.
- **`POST /api/seedmap {cx0, cz0, cx1, cz1, have}`:** the predicted chunks in a box of at most 64 × 64 chunks that the page doesn't already have, nearest the centre first.
- **Page (`ui/index.html`):**
  - With each terrain fetch, it asks for the prediction twice: first the 16 × 16 chunks around the camera, then the whole view.
  - Predicted chunks are drawn only where no real chunk exists, faded to half opacity, in 4-block cells with the same hill shading. A real chunk replaces its predicted one as soon as the region files have it.
  - The map key has "Predicted", and the layers panel a "Predicted terrain" toggle with an explanation.
  - Hover reads "Desert · predicted". The spot panel says "Desert (predicted)", with the height as `~70`.
  - Navigate here works on predicted spots, walking by x and z (`moveToXZ`). Save as waypoint and Set as home are disabled there with a note, because their height is only approximate.

**Speed.** Measured on this laptop:

| What | Time |
|---|---|
| One 8 × 8-chunk tile | about 0.11 s |
| A full Wide view (900 chunks) | 0.96 s |
| The same view again (cached) | 4 ms |

The first run after building is slower (0.8 s), because Windows checks a new program.

**Accuracy against the real saved terrain.** Every 4-block cell of every saved chunk, leaf-topped columns left out (the prediction has no trees):

| Seed | Cells | Land/water agree | Height error, median | Mean miss | Within 8 blocks |
|---|---|---|---|---|---|
| 12345 | 18,229 | 99% | +1 | 3.9 | 91% |
| 67890 | 11,932 | 91% | 0 | 3.7 | 92% |

Seed 67890's lower land/water score is mostly narrow rivers, which 4-block cells can't follow exactly. Spot checks:
- Seed 12345's spawn (90, −35): predicted Dark Forest at height 134. The bot reported `dark_forest`, standing on the canopy at y 142.
- Seed 67890's spawn: predicted Sparse Jungle, and `/observe` said `sparse_jungle`.
- A predicted desert spot said "~70"; after Reveal terrain, the real top there is sand at y 70.

**Live check (seed 67890, fresh world):**
- The Wide view showed the prediction at once. Within seconds the already-generated area around spawn turned real, and the prediction continued it seamlessly (river, coast, jungle edge).
- 600 blocks east, everything was predicted (desert, a river, jungle). Reveal terrain (289 chunks, about 40 s) replaced it with real terrain matching it closely.
- No console errors.

**Tests:** 140 pass. New tests cover:
- the biome ids against cubiomes' enum;
- tiles from a stand-in program: water and depth below sea level, colours, the cache, `have`, only the box returned, and no program means no chunks;
- seed 12345's spawn cell from the real program (skipped if it isn't built).

Nothing in `agent/` or `bot/src` changed, and the bot learns nothing from the prediction.


## 54. 2026-12-14: `full` vs `efficient` results (the §42 queue)

The queue restarted after the power cut (§42; `queue-20261213b.log`) finished at 02:53: 10 runs, the same code (`df7f170999d4`), the same model (`qwen3:4b-instruct`), 5 seeds, budget 150, 90 min per run. Analysis: `eval/results/analysis-20261214-efficient/` (`summary.md`, `significance.md`, charts).

| | `full` | `efficient` |
|---|---|---|
| Tasks succeeded | 13.4 (1–23) | **29.2 (14–35)** |
| Success rate | 50% | **78%** |
| Unique items | 25.6 | 31.4 |
| Iron pickaxe | 3/5 seeds, mean attempt 58 | **4/5 seeds, mean attempt 46** |
| Diamond | 0/5 | **2/5** (attempt 108–127) |
| Deaths | **0.4** | 2.0 |
| LLM calls per run | 216.6 | **4.8** |
| Minutes per run | 60.7 | 70.7 |

Per seed (tasks): 12345 16 → 34, 67890 23 → 32, 24680 22 → 31, **13579 (desert) 1 → 35 (with an iron pickaxe)**, 97531 (desert) 5 → 14.

**Significance** (exact tests, 5 seeds): `efficient` did more tasks on **all 5 seeds**. The paired sign-flip p is 0.0625, the smallest value possible with 5 seeds, and Mann-Whitney gives p = 0.056. The success rate also improved on 5/5 seeds (paired p 0.0625). This is the strongest and most consistent difference in the project, but it still doesn't reach p < 0.05; that would take more seeds. Deaths went up on 4 of 5 seeds (p 0.079/0.125). A note on how to read this: in `efficient`, the bot does more and spends longer underground.

**Caveats for the report:**
- The two configs differ in several ways at once: templates, the tech-tree curriculum, JSON actions, and the skill library off. "Tasks succeeded" counts tasks from different curricula, so the tech-tree milestones (first iron pickaxe, diamond) are the fairer comparison, and they point the same way.
- One `efficient` run (97531) hit the 90 min time limit after 124 of 150 attempts, which only understates `efficient` there.
- The desert result reverses the earlier finding that deserts are a floor for every config (§34–35). Why (tree-finding in the templates, the bot fixes of §40–41) still needs a look in the logs before it goes in the report.
- One run per seed per config.

**Next:** add an "efficient mode" section to `docs/report/report.md` with these numbers, after checking in the logs why `efficient` copes in the desert. (The command page work of §43–53 was tested live on Windows in §52 and merged into `master` with these results.)

## 55. 2026-12-14: your own player is made operator in every play world

**Why.** Each play world (the command page's Start world, `scripts/play.py`) is a new server folder, and a Fresh start deletes it, so being op (for `/gamemode`, `/tp` and so on while watching) had to be set by hand each time.

**What.** A new `.env` setting, `PLAY_OPS` (comma-separated Minecraft names; also read from the environment). The name goes in `.env`, which is not committed, so the shared repo doesn't carry anyone's username; `.env.example` documents it (empty by default). Names that aren't valid player names (`[A-Za-z0-9_]{3,16}`) are skipped. The experiment runner's server (`start_server.sh`, `eval/run_experiment.py`) is unchanged.

**First version: wrong player opped.** It sent `op <name>` to the console once the server was up. The log said "Made <name> a server operator", but in game every op command gave "Unknown or incomplete command". The console's `op` looks the name up at Mojang: a paid account with that name exists, so it opped that account's UUID. On this offline-mode server the player logs in with the offline UUID, a version-3 UUID of `OfflinePlayer:<name>`, so the op entry belonged to someone else.

**Fix.** `World.start()` now writes `ops.json` itself before starting the server (`write_ops`, level 4, `offline_uuid(name)`), replacing any entry with the same name (so the wrong one from the first version goes) and keeping the others. Only when `online_mode` is false; with online mode the real UUIDs aren't ours to compute. New `tests/test_play_ops.py` (3 tests; the offline UUID is checked against the bot's UUID the server stored in `world/playerdata`); 143 tests pass.

**Result.** Restarted the page server and the seed 12345 world: `ops.json` holds the name with its offline UUID, the one the player logged in with. Stopping the page server with a plain `kill` also shut down its world, bot container and agent, so the SIGTERM handling in `ui/server.py` works.

## 56. 2026-12-14: one command turns everything on (`start.sh`, `start.bat`)

**Why.** Using the command page took three steps by hand: start Ollama (it isn't a service on the Fedora laptop), start `ui.server`, open the browser. And processes started in the background kept running after the browser was closed.

**What.** `start.sh` (Linux, macOS) and `start.bat` (Windows, double-click) at the repo root run `scripts/launch.py` with the venv's Python. It:
1. Warns if Docker isn't installed or running (the page still opens; a world can't start).
2. Starts `ollama serve` if `LOCAL_MODEL_URL` (from the environment, `.env`, or `localhost:11434`) doesn't answer, in its own process group, logging to `logs/ui-dev/ollama.log`; warns if `DEV_MODEL` isn't pulled.
3. Starts the page (`ui.server`), copies its output to the terminal and to `logs/ui-dev/launch-<time>.log`, and opens it in the browser (`--no-browser` to skip, `--port` for another port).
It does not start a world (the user's choice): that stays a button on the page. If the page is already running, it only opens it.

**Shutting down.** Ctrl+C or closing the terminal stops the page, which stops the world, bot container and task it started (the SIGTERM handling added to `ui/server.py`), then Ollama, but only if the launcher started it. On Linux and macOS the page runs in its own session, so only the launcher gets the signal and the page gets exactly one SIGTERM. Otherwise closing the terminal would send the page a SIGHUP, which kills it without stopping the server and the container. If the terminal is gone, the page's output keeps going to the log. On Windows, Ctrl+C reaches the page directly and the launcher waits for it.

**Result (Linux).** From nothing running: Ollama up in 5 s, the page in 1 s more. Ctrl+C: page and Ollama stopped, nothing left. With a world on (1 container, 1 server Java process), SIGHUP to the launcher (as when the terminal closes): everything stopped in 2 s, 0 containers and 0 Java left. `start.bat` has not been run on Windows yet.

## 57. 2026-12-14: `docs/CraftMind_explained.pdf`, the whole project explained for presenting

**Why.** The user is presenting the project tomorrow (Agentic AI class) and wanted one document that explains every part properly, with visuals.

**What.** A 23-page PDF built by `docs/report/build_explainer_pdf.py` (reportlab + matplotlib from a separate venv, like the history PDF; instructions are at the top of the script). Sections:
1. the project in one page;
2. agentic AI concepts mapped to the modules that implement them;
3. background (Minecraft, Voyager, ReAct, Reflexion) and a timeline;
4. architecture (diagram, the four processes, the bridge);
5. the agent loop (diagram, a worked example) and each component (perception, primitives, curriculum, planner, prompt, static checks, self-correction, verifier, skill library, reactive body, sandbox);
6. efficient mode;
7. evaluation design;
8. results with charts;
9. the command page with a screenshot;
10. tools and the repository map;
11. limitations and lessons;
12. presenting it: a slide order, a demo checklist and likely questions;
13. glossary and references.

Diagrams and charts are drawn by the script. The numbers come from `eval/results/analysis-final` (§35) and `analysis-20261214-efficient` (§54). The code examples (a static-check rejection, two self-corrections, a JSON-actions call) are real attempts from the run logs. The screenshot is `.impeccable/review/live-1920.png`: the real page, with states fed to a test tab (§46). It uses Open Sans and Liberation Mono when they are installed, otherwise the PDF built-in fonts.
