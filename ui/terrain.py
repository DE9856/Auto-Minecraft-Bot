"""Top-down terrain of a Minecraft world, read from its saved region files (Anvil format, 1.18+).

Only the standard library. For each column it finds the top block from the chunk's MOTION_BLOCKING
heightmap (water and leaves count, flowers and grass don't), the water depth from OCEAN_FLOOR, and
a base colour from Minecraft's own map palette (the colours a map item uses). Only chunks the server
has saved are known; everything else is unexplored. Nothing here talks to the bot.
"""
from __future__ import annotations

import os
import re
import struct
import threading
import zlib
from pathlib import Path

MIN_Y = -64  # overworld floor since 1.18

# Minecraft's MapColor base colours (net.minecraft.world.level.material.MapColor).
GRASS, SAND, WOOL, FIRE, ICE, METAL, PLANT, SNOW, CLAY, DIRT, STONE, WATER, WOOD, QUARTZ = (
    (127, 178, 56), (247, 233, 163), (199, 199, 199), (255, 0, 0), (160, 160, 255), (167, 167, 167), (0, 124, 0),
    (255, 255, 255), (164, 168, 184), (151, 109, 77), (112, 112, 112), (64, 64, 255), (143, 119, 72), (255, 252, 245))
ORANGE, PURPLE, BROWN, GREEN, RED, PODZOL, NETHER, DEEPSLATE, T_WHITE, T_ORANGE, T_CYAN, YELLOW, BLACK = (
    (216, 127, 51), (127, 63, 178), (102, 76, 51), (102, 127, 51), (153, 51, 51), (129, 86, 49), (112, 2, 0),
    (100, 100, 100), (209, 177, 161), (159, 82, 36), (76, 82, 82), (229, 229, 51), (25, 25, 25))

# First match wins. Names are block ids without "minecraft:".
RULES: list[tuple[re.Pattern, tuple[int, int, int]]] = [(re.compile(p), c) for p, c in [
    (r"^(water|bubble_column|kelp|kelp_plant|seagrass|tall_seagrass)$", WATER),
    (r"^lava$", FIRE),
    (r"^grass_block$", GRASS),
    (r"_leaves$|^(short_grass|tall_grass|fern|large_fern|vine|lily_pad|sugar_cane|cactus|sweet_berry_bush|bamboo)$|_sapling$", PLANT),
    (r"^(dandelion|poppy|blue_orchid|allium|azure_bluet|.*_tulip|oxeye_daisy|cornflower|lily_of_the_valley|sunflower|lilac|rose_bush|peony)$", PLANT),
    (r"^(snow|snow_block|powder_snow)$|^white_", SNOW),
    (r"ice$", ICE),
    (r"^(sand|suspicious_sand)$|^sandstone|_sandstone|^birch_(log|wood|planks)|^end_stone|^glowstone$|^bone_block$", SAND),
    (r"^(red_sand|terracotta)$|^red_sandstone|^acacia_(planks|log)", ORANGE),
    (r"^(clay)$", CLAY),
    (r"^(dirt|coarse_dirt|farmland|dirt_path|rooted_dirt|granite|polished_granite|jungle_(log|planks|wood))$", DIRT),
    (r"^(podzol)$|^spruce_(log|planks|wood)|^mangrove_roots$", PODZOL),
    (r"^mycelium$", PURPLE),
    (r"^dark_oak_(log|planks|wood)|^brown_mushroom_block$", BROWN),
    (r"^(moss_block|moss_carpet)$", GREEN),
    (r"^mangrove_(log|planks|wood)$|^red_mushroom_block$", RED),
    (r"^cherry_(log|planks|wood)$", T_WHITE),
    (r"^(diorite|polished_diorite|quartz_block|calcite)$", QUARTZ),
    (r"^(mud|packed_mud|mud_bricks)$", T_CYAN),
    (r"^(orange|.*)_terracotta$", T_ORANGE),
    (r"^(hay_block)$", YELLOW),
    (r"deepslate|^tuff$", DEEPSLATE),
    (r"^(oak_(log|planks|wood)|crafting_table|chest|barrel|.*_door|.*_fence|.*_stairs|.*_slab)$", WOOD),
    (r"^(iron_block|anvil|.*_rail|rail)$", METAL),
    (r"^(netherrack|.*nylium|nether_.*)$", NETHER),
    (r"^(obsidian|coal_block|blackstone)", BLACK),
    (r"wool$|^cobweb$", WOOL),
]]
DEFAULT = STONE  # stone, andesite, gravel, cobblestone, ores and anything unlisted


def color_of(name: str) -> tuple[int, int, int]:
    for pat, col in RULES:
        if pat.search(name):
            return col
    return DEFAULT


# ---------------------------------------------------------------------------------------------- NBT
def _nbt(buf: bytes, i: int, tag: int):
    """Reads one payload of type `tag` at buf[i:]; returns (value, next index)."""
    if tag == 1: return struct.unpack_from(">b", buf, i)[0], i + 1
    if tag == 2: return struct.unpack_from(">h", buf, i)[0], i + 2
    if tag == 3: return struct.unpack_from(">i", buf, i)[0], i + 4
    if tag == 4: return struct.unpack_from(">q", buf, i)[0], i + 8
    if tag == 5: return struct.unpack_from(">f", buf, i)[0], i + 4
    if tag == 6: return struct.unpack_from(">d", buf, i)[0], i + 8
    if tag == 7:
        n = struct.unpack_from(">i", buf, i)[0]; return buf[i + 4:i + 4 + n], i + 4 + n
    if tag == 8:
        n = struct.unpack_from(">H", buf, i)[0]; return buf[i + 2:i + 2 + n].decode("utf-8", "replace"), i + 2 + n
    if tag == 9:
        sub, n = buf[i], struct.unpack_from(">i", buf, i + 1)[0]; i += 5
        out = []
        for _ in range(n):
            v, i = _nbt(buf, i, sub); out.append(v)
        return out, i
    if tag == 10:
        out = {}
        while True:
            t = buf[i]; i += 1
            if t == 0: return out, i
            n = struct.unpack_from(">H", buf, i)[0]; name = buf[i + 2:i + 2 + n].decode("utf-8", "replace"); i += 2 + n
            out[name], i = _nbt(buf, i, t)
    if tag == 11:
        n = struct.unpack_from(">i", buf, i)[0]; return struct.unpack_from(f">{n}i", buf, i + 4), i + 4 + 4 * n
    if tag == 12:
        n = struct.unpack_from(">i", buf, i)[0]; return struct.unpack_from(f">{n}q", buf, i + 4), i + 4 + 8 * n
    raise ValueError(f"bad NBT tag {tag}")


def read_nbt(data: bytes) -> dict:
    if data[0] != 10: raise ValueError("not a compound")
    n = struct.unpack_from(">H", data, 1)[0]
    return _nbt(data, 3 + n, 10)[0]


def _unpack(longs, bits: int, count: int) -> list[int]:
    """Packed long array (entries never span two longs, as since 1.16)."""
    per, mask, out = 64 // bits, (1 << bits) - 1, []
    for v in longs:
        v &= 0xFFFFFFFFFFFFFFFF
        for k in range(per):
            out.append((v >> (k * bits)) & mask)
            if len(out) == count: return out
    return out + [0] * (count - len(out))


# ------------------------------------------------------------------------------------------- chunks
def read_chunk(region: Path, cx: int, cz: int) -> dict | None:
    """One chunk's top layer, or None if it isn't saved (or isn't fully generated)."""
    try:
        with open(region, "rb") as f:
            f.seek(4 * ((cx & 31) + (cz & 31) * 32))
            loc = struct.unpack(">I", f.read(4))[0]
            if not loc: return None
            f.seek((loc >> 8) * 4096)
            length, kind = struct.unpack(">IB", f.read(5))
            raw = f.read(length - 1)
    except (OSError, struct.error):
        return None
    if kind != 2: return None  # zlib only (the default)
    try:
        nbt = read_nbt(zlib.decompress(raw))
    except (zlib.error, ValueError, struct.error, IndexError):
        return None  # being written right now; try again next time
    if not str(nbt.get("Status", "")).endswith("full"): return None
    maps = nbt.get("Heightmaps", {})
    if "MOTION_BLOCKING" not in maps: return None
    top = _unpack(maps["MOTION_BLOCKING"], 9, 256)
    floor = _unpack(maps["OCEAN_FLOOR"], 9, 256) if "OCEAN_FLOOR" in maps else top
    sections = {}
    for s in nbt.get("sections", []):
        bs = s.get("block_states")
        if bs and "palette" in bs:
            sections[s.get("Y")] = bs
    decoded: dict[int, tuple[list, list | None]] = {}

    def block(x: int, y: int, z: int) -> str:
        sy = y >> 4
        if sy not in decoded:
            bs = sections.get(sy)
            if not bs: decoded[sy] = (["air"], None)
            else:
                pal = [p.get("Name", "minecraft:air").removeprefix("minecraft:") for p in bs["palette"]]
                idx = _unpack(bs["data"], max(4, (len(pal) - 1).bit_length()), 4096) if len(pal) > 1 and "data" in bs else None
                decoded[sy] = (pal, idx)
        pal, idx = decoded[sy]
        return pal[0] if idx is None else pal[idx[((y & 15) << 8) | (z << 4) | x]]

    names: list[str] = []
    ids, heights, depths, colors = [], [], [], []
    for k in range(256):
        x, z = k & 15, k >> 4
        y = top[k] + MIN_Y - 1  # the top block itself
        name = block(x, y, z) if y >= MIN_Y else "void"
        if name not in names: names.append(name)
        ids.append(names.index(name))
        heights.append(y)
        depth = max(0, top[k] - floor[k]) if color_of(name) == WATER else 0
        depths.append(depth)
        r, g, b = color_of(name)
        colors.append((r << 16) | (g << 8) | b)
    return {"cx": cx, "cz": cz, "n": names, "i": ids, "h": heights, "d": depths, "c": colors}


class Terrain:
    """Cached reader for one world's overworld region folder."""

    MAX_CHUNKS = 900  # per request (30 × 30 chunks = 480 × 480 blocks)

    def __init__(self, region_dir: Path):
        self.dir = Path(region_dir)
        self.cache: dict[tuple[int, int], tuple[float, dict | None]] = {}
        self.lock = threading.Lock()

    def chunks(self, cx0: int, cz0: int, cx1: int, cz1: int, known: dict[str, float] | None = None) -> list[dict]:
        """Saved chunks in [cx0..cx1] × [cz0..cz1]. Each carries `v`, its region file's mtime;
        chunks whose `v` the caller already has (`known["cx,cz"]`) are left out."""
        if (cx1 - cx0 + 1) * (cz1 - cz0 + 1) > self.MAX_CHUNKS:
            raise ValueError("area too large")
        known = known or {}
        out = []
        mtimes: dict[Path, float | None] = {}
        for cz in range(cz0, cz1 + 1):
            for cx in range(cx0, cx1 + 1):
                region = self.dir / f"r.{cx >> 5}.{cz >> 5}.mca"
                if region not in mtimes:
                    try: mtimes[region] = os.stat(region).st_mtime
                    except OSError: mtimes[region] = None
                mt = mtimes[region]
                if mt is None: continue
                if known.get(f"{cx},{cz}") == mt: continue
                with self.lock:
                    hit = self.cache.get((cx, cz))
                if hit and hit[0] == mt: data = hit[1]
                else:
                    data = read_chunk(region, cx, cz)
                    with self.lock: self.cache[(cx, cz)] = (mt, data)
                if data: out.append({**data, "v": mt})
        return out

    def column(self, x: int, z: int) -> dict | None:
        """The top block at one column: {name, y, depth} (y is the block's own height), or None if not saved."""
        cx, cz = x >> 4, z >> 4
        got = self.chunks(cx, cz, cx, cz)
        if not got: return None
        c, k = got[0], ((z & 15) << 4) | (x & 15)
        return {"name": c["n"][c["i"][k]], "y": c["h"][k], "depth": c["d"][k]}

    # Categories the page can look for ("go to the forest"): name pattern of the top block.
    KINDS = {"forest": r"_leaves$|_log$", "water": r"^water$", "sand": r"^(sand|red_sand)$", "snow": r"^(snow|snow_block|powder_snow)$|ice$"}

    def nearest(self, kind: str, x: float, z: float, radius_chunks: int = 12) -> dict | None:
        """The nearest saved column (dry land for everything but water) whose top block is of `kind`."""
        pat = re.compile(self.KINDS[kind])
        cx, cz = int(x) >> 4, int(z) >> 4
        best = None
        for c in self.chunks(cx - radius_chunks, cz - radius_chunks, cx + radius_chunks, cz + radius_chunks):
            hits = [k for k, n in enumerate(c["n"]) if pat.search(n)]
            if not hits: continue
            for k in range(256):
                if c["i"][k] in hits:
                    bx, bz = c["cx"] * 16 + (k & 15), c["cz"] * 16 + (k >> 4)
                    d = (bx + .5 - x) ** 2 + (bz + .5 - z) ** 2
                    if best is None or d < best[0]:
                        best = (d, {"x": bx, "y": c["h"][k], "z": bz, "name": c["n"][c["i"][k]]})
        return best[1] if best else None
