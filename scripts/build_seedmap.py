"""Build ui/seedmap/bin/seedmap(.exe): the command page's seed-map preview (CHANGELOG §53).

    python scripts/build_seedmap.py [--cc gcc]

Compiles ui/seedmap/seedmap.c with the cubiomes source in third_party/cubiomes (MIT, pinned; see
its README). Needs a C compiler: gcc, cc or clang on PATH (on Windows MinGW's gcc works, 32- or 64-bit,
because the page runs the program, it doesn't load it). Without the program the page works as
before, only without the preview.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CUBIOMES = ROOT / "third_party" / "cubiomes"
SOURCES = [ROOT / "ui" / "seedmap" / "seedmap.c"] + [CUBIOMES / f"{n}.c" for n in
                                                    ("generator", "biomenoise", "biomes", "layers", "noise")]
OUT = ROOT / "ui" / "seedmap" / "bin" / ("seedmap.exe" if os.name == "nt" else "seedmap")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cc", help="the C compiler (default: the first of gcc, cc, clang on PATH)")
    args = ap.parse_args()
    cc = args.cc or next((c for c in ("gcc", "cc", "clang") if shutil.which(c)), None)
    if not cc:
        print("No C compiler found (gcc, cc or clang). Install one, or pass --cc.", file=sys.stderr)
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    cmd = [cc, "-O2", "-std=gnu99", "-I", str(CUBIOMES), "-o", str(OUT), *map(str, SOURCES), "-lm"]
    print(" ".join(cmd))
    if subprocess.run(cmd).returncode != 0:
        print("The build failed.", file=sys.stderr)
        return 1
    print(f"built {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
