"""Measure surface region bounds only. No level contents are exported."""
from pathlib import Path
import re
import struct
import sys

def measure(path):
    with path.open("rb") as f:
        header = f.read(4096 * 1024)
    assert header[:3] == b"MAP"
    rows = []
    for match in re.finditer(rb"Levels/Region\w+\.lvl", header):
        if struct.unpack_from("<I", header, match.start()-4)[0] != len(match[0]):
            continue
        off, size, w, _, d, w2, _, d2, x, _, z = struct.unpack_from("<II9i", header, match.end())
        assert w == w2 and d == d2 and min(w, d)>0 and off+size <= path.stat().st_size
        rows.append((x, x+w, z, z+d))
    low, high, north, south = zip(*rows)
    span = max(high)-min(low)
    print(path.name, len(rows), "X", min(low), max(high), "Z", min(north), max(south),
          "width", span, "at default spacing", span*8)
    return span

if __name__ == "__main__":
    if sys.argv[1:]:
        for p in sys.argv[1:]:
            measure(Path(p))
    else:
        folder = Path(__file__).resolve().parents[2]/".tooling"/"map-extract"
        assert measure(folder/"world001.map") == 8384
        for p in sorted(folder.glob("world001_gdx*.map")):
            measure(p)
