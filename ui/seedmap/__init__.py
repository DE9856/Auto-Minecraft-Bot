"""The seed's predicted map: biome and approximate height per 4-block cell, from cubiomes (CHANGELOG §53).

The page draws it where the world hasn't been generated yet, washed out and labelled as predicted, and
real chunks from the region files replace it as soon as they are saved. It runs ui/seedmap/bin/seedmap(.exe),
built by scripts/build_seedmap.py; without that program `SeedMap.available` is False and the page just
has no preview.
"""
from __future__ import annotations

import os
import struct
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ui.terrain import color_of

HERE = Path(__file__).resolve().parent
PROGRAM = HERE / "bin" / ("seedmap.exe" if os.name == "nt" else "seedmap")
TILE = 8            # chunks per tile side: one run of the program, and the unit of the cache
MAX_TILES = 256     # cached tiles (about 200 KB each in memory, so ~50 MB); 256 tiles cover 2,048 x 2,048 blocks

# Overworld biomes generated since 1.18: the game's numeric id (cubiomes uses the same) -> name and the
# block that usually tops it, coloured like a real block on the map. tests/test_ui.py checks the ids
# against cubiomes' biomes.h (which still uses the pre-1.18 names for renamed biomes).
BIOMES: dict[int, tuple[str, str]] = {
    0: ("ocean", "water"), 1: ("plains", "grass_block"), 2: ("desert", "sand"),
    3: ("windswept_hills", "stone"), 4: ("forest", "oak_leaves"), 5: ("taiga", "spruce_leaves"),
    6: ("swamp", "grass_block"), 7: ("river", "water"), 10: ("frozen_ocean", "ice"), 11: ("frozen_river", "ice"),
    12: ("snowy_plains", "snow"), 14: ("mushroom_fields", "mycelium"), 16: ("beach", "sand"),
    21: ("jungle", "jungle_leaves"), 23: ("sparse_jungle", "grass_block"), 24: ("deep_ocean", "water"),
    25: ("stony_shore", "stone"), 26: ("snowy_beach", "snow"), 27: ("birch_forest", "birch_leaves"),
    29: ("dark_forest", "dark_oak_leaves"), 30: ("snowy_taiga", "snow"), 32: ("old_growth_pine_taiga", "spruce_leaves"),
    34: ("windswept_forest", "spruce_leaves"), 35: ("savanna", "grass_block"), 36: ("savanna_plateau", "grass_block"),
    37: ("badlands", "terracotta"), 38: ("wooded_badlands", "coarse_dirt"), 44: ("warm_ocean", "water"),
    45: ("lukewarm_ocean", "water"), 46: ("cold_ocean", "water"), 47: ("deep_warm_ocean", "water"),
    48: ("deep_lukewarm_ocean", "water"), 49: ("deep_cold_ocean", "water"), 50: ("deep_frozen_ocean", "ice"),
    129: ("sunflower_plains", "grass_block"), 131: ("windswept_gravelly_hills", "gravel"),
    132: ("flower_forest", "oak_leaves"), 140: ("ice_spikes", "packed_ice"), 155: ("old_growth_birch_forest", "birch_leaves"),
    160: ("old_growth_spruce_taiga", "spruce_leaves"), 163: ("windswept_savanna", "grass_block"),
    165: ("eroded_badlands", "terracotta"), 168: ("bamboo_jungle", "bamboo"), 174: ("dripstone_caves", "stone"),
    175: ("lush_caves", "moss_block"), 177: ("meadow", "grass_block"), 178: ("grove", "snow"),
    179: ("snowy_slopes", "snow"), 180: ("jagged_peaks", "snow"), 181: ("frozen_peaks", "packed_ice"),
    182: ("stony_peaks", "stone"), 183: ("deep_dark", "deepslate"), 184: ("mangrove_swamp", "mangrove_leaves"),
    185: ("cherry_grove", "cherry_leaves"), 186: ("pale_garden", "pale_oak_leaves"),
}
SEA = 63   # the surface of the sea; a cell whose ground is below it shows water


def _rgb(name: str) -> int:
    r, g, b = color_of(name)
    return r << 16 | g << 8 | b


class SeedMap:
    """Predicted chunks for one seed and version, computed in tiles and cached."""

    def __init__(self, seed: int, version: str, program: Path = PROGRAM):
        self.seed, self.version, self.program = seed, version, program
        self._tiles: dict[tuple[int, int], list[dict]] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=max(2, min(6, (os.cpu_count() or 2) // 2)))

    @property
    def available(self) -> bool:
        return self.program.is_file()

    def _run(self, tx: int, tz: int) -> list[dict]:
        """One tile (TILE x TILE chunks) from the program."""
        n = TILE * 4
        raw = subprocess.run([str(self.program), self.version, str(self.seed), str(tx * n), str(tz * n), str(n), str(n)],
                             capture_output=True, timeout=60, check=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        vals = struct.unpack(f"<{2 * n * n}h", raw)
        chunks = []
        for j in range(TILE):
            for i in range(TILE):
                names, idx, cols, hs, ds = [], [], [], [], []
                for cz in range(4):          # the chunk's 4 x 4 cells, row by row
                    for cx in range(4):
                        k = 2 * ((j * 4 + cz) * n + i * 4 + cx)
                        bid, y = vals[k], vals[k + 1]
                        name, top = BIOMES.get(bid, (f"biome_{bid}", "grass_block"))
                        under = y < SEA - 1       # ground below sea level: the sea (or its ice) is on top
                        if under and top not in ("ice", "packed_ice"):
                            top = "water"
                        if name not in names:
                            names.append(name)
                        idx.append(names.index(name))
                        cols.append(_rgb(top))
                        hs.append(SEA - 1 if under else y)
                        ds.append(SEA - 1 - y if top == "water" else 0)
                chunks.append({"cx": tx * TILE + i, "cz": tz * TILE + j, "n": names, "i": idx, "c": cols, "h": hs, "d": ds})
        return chunks

    def _tile(self, tx: int, tz: int) -> list[dict]:
        with self._lock:
            got = self._tiles.get((tx, tz))
        if got is None:
            got = self._run(tx, tz)
            with self._lock:
                if len(self._tiles) >= MAX_TILES:
                    self._tiles.clear()
                self._tiles[(tx, tz)] = got
        return got

    def chunks(self, cx0: int, cz0: int, cx1: int, cz1: int, have: set[str] | None = None) -> list[dict]:
        """Predicted chunks in the box (inclusive) not in `have` ("cx,cz" keys), nearest the centre first."""
        if not self.available:
            return []
        have = have or set()
        tiles = {(cx // TILE, cz // TILE) for cx in range(cx0, cx1 + 1) for cz in range(cz0, cz1 + 1)
                 if f"{cx},{cz}" not in have}
        mx, mz = (cx0 + cx1) / 2 / TILE, (cz0 + cz1) / 2 / TILE
        order = sorted(tiles, key=lambda t: (t[0] + .5 - mx) ** 2 + (t[1] + .5 - mz) ** 2)
        out = []
        for tile in self._pool.map(lambda t: self._tile(*t), order):
            out += [c for c in tile if cx0 <= c["cx"] <= cx1 and cz0 <= c["cz"] <= cz1 and f"{c['cx']},{c['cz']}" not in have]
        return out
