"""Lay parts out on the X2D's plate in rows, as copies of their STLs moved to bed coordinates, for slicing with
--arrange 0: the plate sliced is the plate checked. Standard library only (run with python3 -I).

    python3 -I plate.py OUTDIR [--x-min 20.5] [--gap 6] [--edge 5] PART.stl:COUNT ...

Each part keeps its orientation (they're built lying as they print). Rows run along x from --x-min + --edge; a part
that doesn't fit the row starts the next one. --x-min is the nozzle's reach: the X2D's auxiliary nozzle can't print
at x < 20.5 mm. Exits 1 if the parts don't fit the bed. Prints one line per copy and writes plate.json.
"""
import argparse
import json
import os
import struct
import sys

BED = 256.0


def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    n = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + 50 * n:
        sys.exit(f"{path}: not a binary STL")
    return data, n


def bounds(data, n):
    lo, hi = [float("inf")] * 3, [float("-inf")] * 3
    for k in range(n):
        v = struct.unpack_from("<12f", data, 84 + 50 * k)
        for p in range(3):
            for a in range(3):
                c = v[3 + 3 * p + a]
                lo[a], hi[a] = min(lo[a], c), max(hi[a], c)
    return lo, hi


def moved(data, n, dx, dy, dz):
    out = bytearray(data[:84])
    for k in range(n):
        off = 84 + 50 * k
        v = list(struct.unpack_from("<12f", data, off))
        for p in range(3):
            v[3 + 3 * p] += dx
            v[4 + 3 * p] += dy
            v[5 + 3 * p] += dz
        out += struct.pack("<12f", *v) + data[off + 48:off + 50]
    return bytes(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir")
    ap.add_argument("parts", nargs="+")
    ap.add_argument("--x-min", type=float, default=0.0)
    ap.add_argument("--gap", type=float, default=6.0)
    ap.add_argument("--edge", type=float, default=5.0)
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    items = []
    for spec in a.parts:
        path, _, count = spec.rpartition(":")
        if not path:
            path, count = spec, "1"
        data, n = read_stl(path)
        lo, hi = bounds(data, n)
        items += [(path, data, n, lo, hi)] * int(count)
    # tallest (in y) first, so each row is as deep as its first part
    items.sort(key=lambda it: (-(it[4][1] - it[3][1]), -(it[4][0] - it[3][0])))
    x0, x1, y = a.x_min + a.edge, BED - a.edge, a.edge
    x, row_h, placed = x0, 0.0, []
    for path, data, n, lo, hi in items:
        w, h = hi[0] - lo[0], hi[1] - lo[1]
        if x + w > x1:
            x, y, row_h = x0, y + row_h + a.gap, 0.0
        if y + h > BED - a.edge or x + w > x1:
            sys.exit(f"doesn't fit: {os.path.basename(path)} at row y {y:.1f}")
        name = f"{len(placed) + 1:02d}-{os.path.basename(path)}"
        with open(os.path.join(a.outdir, name), "wb") as f:
            f.write(moved(data, n, x - lo[0], y - lo[1], -lo[2]))
        placed.append({"file": name, "x": [round(x, 2), round(x + w, 2)], "y": [round(y, 2), round(y + h, 2)]})
        print(f"{name:32s} x {x:6.1f}-{x + w:6.1f}  y {y:6.1f}-{y + h:6.1f}")
        x, row_h = x + w + a.gap, max(row_h, h)
    with open(os.path.join(a.outdir, "plate.json"), "w") as f:
        json.dump({"x_min": a.x_min, "edge": a.edge, "gap": a.gap, "parts": placed}, f, indent=2)


if __name__ == "__main__":
    main()
