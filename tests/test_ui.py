"""The command UI (ui/): reading commands into tasks, and the HTTP API without a world or a model."""

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from agent.mcdata import game_data
from ui import commands

ITEMS = game_data().items
ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("text, item, count", [
    ("go mine diamonds", "diamond", 1),
    ("make me 2 iron pickaxes", "iron_pickaxe", 2),
    ("get some wood", "oak_log", 8),
    ("mine iron", "raw_iron", 1),
    ("smelt 5 iron", "iron_ingot", 5),
    ("craft a crafting table", "crafting_table", 1),
    ("mine diamond ore", "diamond", 1),
    ("get me a stack of cobblestone", "cobblestone", 64),
    ("3 iron_ingot", "iron_ingot", 3),
    ("get food", "cooked_beef", 3),
    ("Go get 500 sticks!", "stick", 64),  # capped
])
def test_rules(text, item, count):
    assert commands.parse_rules(text, ITEMS) == {"item": item, "count": count, "how": "rules"}


@pytest.mark.parametrize("text", ["go explore the cave and look around", "hello", ""])
def test_rules_give_up(text):
    assert commands.parse_rules(text, ITEMS) is None


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def chat(self, messages, purpose, schema=None):
        self.calls += 1
        assert schema is commands.SCHEMA
        return self.reply


def test_model_fallback_is_checked():
    assert commands.parse("bring me something shiny to trade", ITEMS, FakeLLM('{"item": "emerald", "count": 2}')) == \
        {"item": "emerald", "count": 2, "how": "model", "why": ""}
    # An ore block becomes its drop; a name that isn't an item is refused.
    assert commands.parse("the blue stuff underground", ITEMS, FakeLLM('{"item": "lapis_ore", "count": 1}'))["item"] == "lapis_lazuli"
    assert "error" in commands.parse("do a dance", ITEMS, FakeLLM('{"item": "rm -rf /", "count": 1}'))
    llm = FakeLLM("{}")
    commands.parse("go mine diamonds", ITEMS, llm)
    assert llm.calls == 0  # the rules were enough


@pytest.fixture
def api():
    from ui.server import App, make_handler
    app = App(mc_port=25999, bridge_port=3999)
    app._llm = FakeLLM('{"item": "torch", "count": 4}')
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(app))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def call(path, body=None):
        req = urllib.request.Request(base + path, None if body is None else json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.load(r) if "json" in r.headers["Content-Type"] else r.read()
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)
    yield call
    httpd.shutdown()


def test_api_without_a_world(api):
    status, page = api("/")
    assert status == 200 and b"CraftMind" in page
    status, s = api("/api/state")
    assert status == 200 and s["world"] == "off" and not s["agent"] and len(s["seeds"]) == 5
    assert api("/api/parse", {"text": "go mine diamonds"}) == (200, {"tasks": [{"kind": "obtain", "item": "diamond", "count": 1, "how": "rules"}]})
    assert api("/api/parse", {"text": "light up the base please"})[1]["tasks"][0]["item"] == "torch"
    # movement needs a world (home, terrain); unsupported requests are refused, not guessed
    assert "home" in api("/api/parse", {"text": "return to base"})[1]["error"]
    assert "Start the world" in api("/api/parse", {"text": "find a village"})[1]["error"]
    assert "explore" in api("/api/parse", {"text": "explore the area"})[1]["error"]
    assert api("/api/status")[0] == 503
    assert api("/api/parse", {"text": "go to 10 70 -5"}) == (200, {"tasks": [{"kind": "navigate", "x": 10, "y": 70, "z": -5, "label": "10 70 -5", "how": "rules"}]})
    assert api("/api/places") == (200, {"home": None, "waypoints": [], "structures": []})
    assert "start a world" in api("/api/places", {"op": "home", "x": 1, "y": 2, "z": 3})[1]["error"]
    assert api("/api/terrain", {"cx0": 0, "cz0": 0, "cx1": 1, "cz1": 1})[1]["chunks"] == []
    assert "start the world" in api("/api/navigate", {"x": 1, "z": 2})[1]["error"]
    assert api("/api/navigate/cancel", {})[0] == 400
    assert api("/api/queue/remove", {"id": 7})[0] == 400
    assert api("/api/observe")[0] == 503
    status, err = api("/api/run", {"item": "diamond", "count": 1, "budget": 150, "config": "efficient"})
    assert status == 400 and "start the world" in err["error"]
    assert api("/api/stop", {})[0] == 400
    assert api("/api/world/stop", {})[0] == 400


@pytest.mark.parametrize("text, want", [
    ("go to 120 64 -30", {"coords": [120, 64, -30]}),
    ("walk to 10 -20", {"coords": [10, None, -20]}),
    ("Return to base.", {"place": "home"}),
    ("go home", {"place": "home"}),
    ("go to the forest", {"kind": "forest"}),
    ("head to the nearest lake", {"kind": "water"}),
    ("go to Mine entrance", {"waypoint": "Mine entrance"}),
    ("go mine diamonds", None),
    ("get some wood", None),
    ("go to the mall", None),       # not a saved place: left to the item rules / model
])
def test_parse_move(text, want):
    assert commands.parse_move(text, ["Mine entrance"]) == want


def test_unsupported_moves_and_splitting():
    assert commands.parse_move("Find a village.") == {"structure": "village"}
    assert commands.parse_move("where is the nearest witch hut") == {"structure": "swamp_hut"}
    assert commands.parse_move("Find food") is None     # an item, not a place
    assert "error" in commands.parse_move("Explore the surrounding area.")
    assert commands.split_parts("Gather 16 oak logs and return to base.") == ["Gather 16 oak logs", "return to base."]
    assert commands.split_parts("mine iron and coal") == ["mine iron and coal"]  # only split where a movement starts


def _nbt_region(tmp_path, cx, cz, top_name, height):
    """A one-chunk region file: every column's top block is `top_name` at y = height - 1, stone below."""
    import struct, zlib
    def tag(t, name, payload): n = name.encode(); return bytes([t]) + struct.pack(">H", len(n)) + n + payload
    def string(v): b = v.encode(); return struct.pack(">H", len(b)) + b
    def longs(vals): return struct.pack(">i", len(vals)) + struct.pack(f">{len(vals)}q", *vals)
    def pack(values, bits):
        per, out = 64 // bits, []
        for i in range(0, len(values), per):
            v = 0
            for k, x in enumerate(values[i:i + per]): v |= x << (k * bits)
            out.append(v - (1 << 64) if v >= 1 << 63 else v)
        return out
    hm = pack([height + 64] * 256, 9)
    sy = (height - 1) >> 4
    idx = [1 if y == ((height - 1) & 15) else (0 if y < ((height - 1) & 15) else 2) for y in range(16) for _ in range(256)]
    palette = b"".join(tag(8, "Name", string(f"minecraft:{n}")) + b"\0" for n in ("stone", top_name, "air"))
    section = (tag(1, "Y", struct.pack(">b", sy)) +
               tag(10, "block_states", tag(9, "palette", bytes([10]) + struct.pack(">i", 3) + palette) + tag(12, "data", longs(pack(idx, 4))) + b"\0") + b"\0")
    root = tag(10, "", tag(8, "Status", string("minecraft:full")) +
               tag(10, "Heightmaps", tag(12, "MOTION_BLOCKING", longs(hm)) + tag(12, "OCEAN_FLOOR", longs(hm)) + b"\0") +
               tag(9, "sections", bytes([10]) + struct.pack(">i", 1) + section) + b"\0")
    data = zlib.compress(root)
    body = struct.pack(">IB", len(data) + 1, 2) + data
    header = bytearray(8192)
    struct.pack_into(">I", header, 4 * ((cx & 31) + (cz & 31) * 32), (2 << 8) | ((len(body) + 4095) // 4096))
    (tmp_path / f"r.{cx >> 5}.{cz >> 5}.mca").write_bytes(bytes(header) + body + b"\0" * (-len(body) % 4096))
    return tmp_path


def test_terrain_reads_a_region_file(tmp_path):
    from ui.terrain import Terrain, GRASS
    t = Terrain(_nbt_region(tmp_path, 2, -1, "grass_block", 70))
    got = t.chunks(0, -2, 3, 0)
    assert [(c["cx"], c["cz"]) for c in got] == [(2, -1)]
    c = got[0]
    assert set(c["h"]) == {69} and c["n"][c["i"][0]] == "grass_block"
    assert c["c"][0] == (GRASS[0] << 16) | (GRASS[1] << 8) | GRASS[2]
    assert t.column(37, -5) == {"name": "grass_block", "y": 69, "depth": 0}
    assert t.column(0, 0) is None                       # not saved: unexplored, not guessed
    assert t.chunks(0, -2, 3, 0, known={"2,-1": c["v"]}) == []   # the page already has it
    assert t.nearest("forest", 0, 0) is None and t.nearest("water", 0, 0) is None


class FakeBridge:
    """A stand-in for the bot's bridge: /observe and /execute, moving the bot by a script of positions."""
    def __init__(self, script):
        from http.server import BaseHTTPRequestHandler
        self.script, self.calls = list(script), []
        bridge = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def _send(self, body):
                data = json.dumps(body).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(data)
            def do_GET(self):
                self._send({"position": bridge.script[0][0] if bridge.script else {"x": 0, "y": 64, "z": 0}})
            def do_POST(self):
                bridge.calls.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                pos, err, *events = bridge.script.pop(0) if len(bridge.script) > 1 else bridge.script[0]
                self._send({"success": err is None, "error": err, "events": events[0] if events else [],
                            "observation": {"position": pos}})
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.port = self.httpd.server_address[1]


def _walk(script, wait_for=("arrived", "failed", "cancelled")):
    import time
    from ui.server import App
    bridge = FakeBridge(script)
    app = App(mc_port=25999, bridge_port=bridge.port)
    app.world_status = "on"
    app.world = type("W", (), {"name": "test-world", "server": None, "seed": 1})()
    assert app.navigate(20, 64, 0, "spot") is None
    for _ in range(100):
        ends = [json.loads(r["text"]) for r in app.lines if r["kind"] == "nav" and json.loads(r["text"])["op"] in wait_for]
        if ends and app.nav is None:
            break
        time.sleep(.05)
    bridge.httpd.shutdown()
    return app, bridge, [json.loads(r["text"]) for r in app.lines if r["kind"] == "nav"]


def test_navigation_arrives_through_move_to():
    timeout = {"type": "Timeout", "message": "Program timed out"}
    app, bridge, nav = _walk([({"x": 0, "y": 64, "z": 0}, timeout), ({"x": 10, "y": 64, "z": 0}, timeout), ({"x": 20, "y": 64, "z": 0}, None)])
    assert nav[0]["op"] == "start" and nav[-1]["op"] == "arrived"
    assert bridge.calls[0]["code"] == "return await moveTo(20, 64, 0, 2)" and bridge.calls[0]["timeout_ms"] == 20000
    assert [e["dist"] for e in nav if e["op"] == "progress"][-1] < 1


def test_navigation_reports_failures_honestly():
    no_path = {"type": "PrimitiveError", "message": "moveTo: could not get there (No path to the goal!)"}
    _, _, nav = _walk([({"x": 0, "y": 64, "z": 0}, no_path)])
    assert nav[-1]["op"] == "failed" and "No path" in nav[-1]["why"]
    stuck = {"type": "Timeout", "message": "Program timed out"}
    _, bridge, nav = _walk([({"x": 5, "y": 64, "z": 0}, stuck)])   # never gets closer
    assert nav[-1]["op"] == "failed" and "stopped getting closer" in nav[-1]["why"] and len(bridge.calls) <= 5
    # killed while the body was already fighting: the error says "Interrupted", the events say "death"
    fought = {"type": "Interrupted", "message": "Program stopped early because a zombie attacked."}
    _, bridge, nav = _walk([({"x": 1, "y": 64, "z": 0}, fought, [{"type": "reflex", "text": "fight"}, {"type": "death", "text": "Bot died"}])])
    assert nav[-1] == {"op": "failed", "why": "The bot died on the way."} and len(bridge.calls) == 1


def test_walks_under_leaves_go_by_x_and_z():
    """The heightmap's top under trees is the canopy; a bot with moveToXZ walks there by x and z instead."""
    from ui.server import App
    cols = {(0, 0): {"name": "dark_oak_leaves", "y": 139, "depth": 0}, (1, 0): {"name": "grass_block", "y": 70, "depth": 0}}
    terrain = type("T", (), {"column": lambda self, x, z: cols.get((x, z))})()
    app = type("A", (App,), {"terrain": property(lambda self: terrain)})(mc_port=25999, bridge_port=1)
    app.bot_status = lambda: {"yaw": 0}                 # a bot with /status, so with moveToXZ
    assert app.surface_y(0, 0) is None and app.surface_y(1, 0) == 71 and app.surface_y(5, 5) is None
    app.bot_status = lambda: None                       # an older bot: keep the canopy height (it has no moveToXZ)
    assert app.surface_y(0, 0) == 140


def test_seedmap_biome_ids_match_cubiomes():
    """ui.seedmap's id -> name table, checked against the pinned cubiomes enum (pre-1.18 names for renamed biomes)."""
    import re
    from ui.seedmap import BIOMES
    src = (ROOT / "third_party" / "cubiomes" / "biomes.h").read_text()
    body = re.sub(r"//.*", "", src[src.index("enum BiomeID"):].split("{", 1)[1].split("};", 1)[0])
    ids, cur, named = {}, -1, {}
    for part in filter(None, (p.strip() for p in body.split(","))):
        name, _, val = (s.strip() for s in part.partition("="))
        if m := re.fullmatch(r"(\w+)\s*\+\s*128", val):   # the "variant" biomes: sunflower_plains = plains+128
            cur = named[m.group(1)] + 128
        elif val and not re.fullmatch(r"-?(0x)?[0-9a-fA-F]+", val):
            continue                      # an alias of another name
        else:
            cur = int(val, 0) if val else cur + 1
        named[name] = cur
        ids.setdefault(cur, set()).add(name)
    renamed = {"windswept_hills": "mountains", "snowy_plains": "snowy_tundra", "sparse_jungle": "jungle_edge",
               "stony_shore": "stone_shore", "old_growth_pine_taiga": "giant_tree_taiga", "windswept_forest": "wooded_mountains",
               "wooded_badlands": "wooded_badlands_plateau", "windswept_gravelly_hills": "gravelly_mountains",
               "old_growth_birch_forest": "tall_birch_forest", "old_growth_spruce_taiga": "giant_spruce_taiga",
               "windswept_savanna": "shattered_savanna"}
    for bid, (name, _) in BIOMES.items():
        assert renamed.get(name, name) in ids.get(bid, set()), (bid, name, ids.get(bid))


def test_seedmap_tiles(monkeypatch):
    """Predicted chunks from the program's output: water below sea level, ice on frozen seas, cache, `have`, order."""
    import struct
    import ui.seedmap as sm
    runs = []

    def fake_run(cmd, **kw):   # every cell: plains at 70, except cell (0, 0) of each tile deep ocean at 40
        x4, z4, n = int(cmd[3]), int(cmd[4]), int(cmd[5])
        runs.append((x4, z4))
        vals = []
        for j in range(n):
            for i in range(n):
                vals += [24, 40] if (i, j) == (0, 0) else [1, 70]
        return type("R", (), {"stdout": struct.pack(f"<{len(vals)}h", *vals)})()
    monkeypatch.setattr(sm.subprocess, "run", fake_run)
    s = sm.SeedMap(1, "1.21.1", program=Path(__file__))   # any existing file counts as the program
    got = s.chunks(0, 0, 9, 1)
    assert sorted(runs) == [(0, 0), (32, 0)] and len(got) == 20            # two 8 x 8-chunk tiles, only the box returned
    first = next(c for c in got if (c["cx"], c["cz"]) == (0, 0))
    assert first["n"][first["i"][0]] == "deep_ocean" and first["h"][0] == 62 and first["d"][0] == 22
    assert first["n"][first["i"][1]] == "plains" and first["h"][1] == 70 and first["d"][1] == 0
    assert first["c"][1] == 127 << 16 | 178 << 8 | 56                        # grass, as on the real map
    assert s.chunks(0, 0, 9, 1, have={"0,0"}) and len(runs) == 2             # cached: no new runs
    assert all(c["cx"] or c["cz"] for c in s.chunks(0, 0, 1, 1, have={"0,0"}))
    assert sm.SeedMap(1, "1.21.1", program=Path("missing")).chunks(0, 0, 1, 1) == []


@pytest.mark.skipif(not (ROOT / "ui" / "seedmap" / "bin").is_dir(), reason="seedmap not built (scripts/build_seedmap.py)")
def test_seedmap_program_knows_a_real_spot():
    """Seed 12345's spawn (90, -35) is dark forest on a hill, as the live world showed (CHANGELOG §53)."""
    from ui.seedmap import SeedMap
    c = next(c for c in SeedMap(12345, "1.21.1").chunks(5, -3, 5, -3))
    k = ((-35 % 16) >> 2) * 4 + ((90 % 16) >> 2)
    assert c["n"][c["i"][k]] == "dark_forest" and 120 < c["h"][k] < 150


def test_tasks_wait_in_the_queue_behind_a_walk():
    from ui.server import App
    app = App(mc_port=25999, bridge_port=1)
    app.world_status = "on"
    app.nav = {"x": 0, "y": 64, "z": 0, "label": "x", "cancel": False}   # a walk is going on
    app._items = ITEMS
    assert app.run_task("diamond", 1, 150, "efficient", "mine diamonds") is None
    assert app.navigate(5, 70, 5, "home") is None
    assert [(q["kind"], q["label"]) for q in app.state()["queue"]] == [("obtain", "1 diamond"), ("navigate", "home")]
    assert app.unqueue(app.queue[0]["id"]) is None and len(app.queue) == 1
    assert app.unqueue(999) is not None


def test_texture_routes_stay_inside_the_texture_folder():
    from ui.server import texture
    assert texture("entity", "zombie/zombie").name == "zombie.png"   # a mob skin, for the map markers
    assert texture("entity", "chicken").name == "chicken.png"
    assert texture("entity", "../../etc/passwd") is None and texture("entity", "a/b/c") is None
    assert texture("item", "diamond").name == "diamond.png" and texture("item", "../x") is None


def test_locate_reads_the_servers_answer(tmp_path, monkeypatch):
    """`locate structure` goes to the server console; the answer is read back from the server log."""
    import ui.server as srv
    monkeypatch.setattr(srv, "PLACES", tmp_path / "places.json")
    log = tmp_path / "server.log"
    log.write_text("[12:00:00] [Server thread/INFO]: Done (3.2s)!\n")
    answers = {"#minecraft:village": "The nearest minecraft:village_plains (#minecraft:village) is at [-224, ~, 176] (321 blocks away)",
               "minecraft:igloo": "Could not find a structure of type \"minecraft:igloo\" nearby"}

    class Console:   # the server's stdin: answers each locate in the log, like the real server
        sent = []
        def write(self, line):
            self.sent.append(line)
            with open(log, "a") as f:
                f.write(f"[12:00:01] [Server thread/INFO]: {answers[line.split()[-1]]}\n")
        def flush(self): pass
    server = type("P", (), {"stdin": Console(), "poll": lambda self: None})()
    app = srv.App(mc_port=25999, bridge_port=1)
    app.world_status = "on"
    app.world = type("W", (), {"name": "w", "server": server, "out": tmp_path, "seed": 1})()
    found = app.locate("village")
    assert found == {"kind": "village", "name": "village_plains", "label": "village", "x": -224, "z": 176, "distance": 321}
    assert Console.sent[0] == "execute at CraftMindBot run locate structure #minecraft:village\n"
    assert app.places()["structures"] == [{"kind": "village", "name": "village_plains", "label": "village", "x": -224, "z": 176}]
    assert "no igloo" in app.locate("igloo")
    assert "can't look for" in app.locate("castle")
    # far, unexplored: needs moveToXZ, which only a bot with /status has; this one has none
    assert "moveToXZ" in app.navigate(-224, None, 176, "nearest village")


def test_reveal_generates_tiles_and_releases_them(tmp_path):
    import re, time
    import ui.server as srv
    log = tmp_path / "server.log"
    log.write_text("")
    made = set()

    class Console:   # the server's stdin; answers forceload like the real server and "generates" the tile
        sent, refuse = [], False
        def write(self, line):
            self.sent.append(line.strip())
            m = re.match(r"forceload add (-?\d+) (-?\d+) (-?\d+) (-?\d+)", line)
            if not m:
                return
            with open(log, "a") as f:
                if self.refuse:
                    f.write("[12:00:01] [Server thread/INFO]: Too many chunks in the specified area (maximum 256, specified 289)\n")
                else:
                    made.add(tuple(int(v) >> 4 for v in m.groups()))
                    f.write("[12:00:01] [Server thread/INFO]: Marked 256 chunks in minecraft:overworld from [0, 0] to [15, 15] to be force loaded\n")
        def flush(self): pass
    app = srv.App(mc_port=25999, bridge_port=1)
    app.world_status, app.reveal_pause = "on", (0, 0)
    app.world = type("W", (), {"name": "w", "out": tmp_path, "seed": 1,
                               "server": type("P", (), {"stdin": Console(), "poll": lambda self: None})()})()
    size = lambda b: (b[2] - b[0] + 1) * (b[3] - b[1] + 1)
    app._saved = lambda b: size(b) if tuple(b) in made or tuple(b) == (-8, -8, 7, 7) else 0   # that tile exists already

    def run():
        assert app.reveal(0, 0, 128) is None
        assert "already" in app.reveal(0, 0, 128)
        for _ in range(200):
            if app.reveal_job is None:
                break
            time.sleep(.05)
        return [json.loads(r["text"]) for r in app.lines if r["kind"] == "reveal"]

    ev = run()
    assert ev[-1]["op"] == "done" and ev[-1]["done"] == ev[-1]["total"] == 17 * 17
    adds = [c for c in Console.sent if c.startswith("forceload add")]
    removes = [c for c in Console.sent if c.startswith("forceload remove")]
    assert len(adds) == 3 and "forceload add -128 -128 127 127" not in adds        # the generated tile is skipped
    assert sorted(a.replace("add", "remove") for a in adds) == sorted(removes)  # every tile is released again
    Console.refuse = True
    made.clear()
    app._saved = lambda b: 0
    app.lines.clear()
    ev = run()
    assert ev[-1]["op"] == "failed" and "Too many chunks" in ev[-1]["why"]
    assert len([c for c in Console.sent if c.startswith("forceload remove")]) == 4   # released even when refused
    assert "radius" in app.reveal(0, 0, 1000) and app.reveal_job is None
