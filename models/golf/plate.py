"""Lay parts out on the X2D's plate in rows, as copies of their STLs moved to bed coordinates, for slicing with
--arrange 0: the plate sliced is the plate checked. Standard library only (run with python3 -I).

    python3 -I plate.py OUTDIR [--x-min 20.5] [--gap 12] [--edge 7] PART.stl:COUNT ...

Each part keeps its orientation (they're built lying as they print). Parts go in rows along x, tallest first; a part
that doesn't fit the row starts the next one. The rows are as long as makes the layout most nearly square, and the
whole layout moves to the middle of the space it may use, so a plate that doesn't fill the bed sits in its middle, as
far from every edge as it can: a plate packed into the front left corner lifted there in ABS on 2026-12-23, and the
bed's edges and its front, by the door, are its coolest parts. --x-min is
the nozzle's reach: the X2D's auxiliary nozzle can't print at x < 20.5 mm. --edge keeps every part that far from the
bed's edges and --gap that far apart: with a brim, at least the brim's width plus 2 mm from the edge, and twice its
width apart so each part keeps its own brim. Exits 1 if the parts don't fit the bed. Prints one line per copy and
writes plate.json.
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


def pack(items, x0, y0, x1, y1, gap, report=False):
    """Rows from (x0, y0), none past x1 or y1: [(item, x, y, w, h)], or None if they don't fit."""
    x, y, row_h, rows = x0, y0, 0.0, []
    for item in items:
        lo, hi = item[3], item[4]
        w, h = hi[0] - lo[0], hi[1] - lo[1]
        if x + w > x1:
            x, y, row_h = x0, y + row_h + gap, 0.0
        if y + h > y1 or x + w > x1:
            if report:
                sys.exit(f"doesn't fit: {os.path.basename(item[0])} at row y {y:.1f}")
            return None
        rows.append((item, x, y, w, h))
        x, row_h = x + w + gap, max(row_h, h)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir")
    ap.add_argument("parts", nargs="+")
    ap.add_argument("--x-min", type=float, default=0.0)
    ap.add_argument("--gap", type=float, default=12.0)  # two 5 mm brims and 2 mm between them
    ap.add_argument("--edge", type=float, default=7.0)  # a 5 mm brim and 2 mm to the bed's edge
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
    x0, x1, y0, y1 = a.x_min + a.edge, BED - a.edge, a.edge, BED - a.edge
    widest = max(it[4][0] - it[3][0] for it in items)
    best = None
    for k in range(int(x1 - x0 - widest) + 2):  # rows from the widest part's length to the whole bed, 1 mm apart
        rows = pack(items, x0, y0, min(x0 + widest + k, x1), y1, a.gap)
        if rows:
            w = max(r[1] + r[3] for r in rows) - x0
            h = max(r[2] + r[4] for r in rows) - y0
            if best is None or max(w, h) < best[0]:
                best = (max(w, h), rows)
    if best is None:
        pack(items, x0, y0, x1, y1, a.gap, report=True)  # exits, naming the part that doesn't fit
    rows = best[1]
    # the layout's middle onto the middle of the space it may use; it fit there, so it still fits
    dx = (x0 + x1) / 2 - (min(r[1] for r in rows) + max(r[1] + r[3] for r in rows)) / 2
    dy = (y0 + y1) / 2 - (min(r[2] for r in rows) + max(r[2] + r[4] for r in rows)) / 2
    placed = []
    for (path, data, n, lo, _hi), x, y, w, h in rows:
        x, y = x + dx, y + dy
        name = f"{len(placed) + 1:02d}-{os.path.basename(path)}"
        with open(os.path.join(a.outdir, name), "wb") as f:
            f.write(moved(data, n, x - lo[0], y - lo[1], -lo[2]))
        placed.append({"file": name, "x": [round(x, 2), round(x + w, 2)], "y": [round(y, 2), round(y + h, 2)]})
        print(f"{name:32s} x {x:6.1f}-{x + w:6.1f}  y {y:6.1f}-{y + h:6.1f}")
    with open(os.path.join(a.outdir, "plate.json"), "w") as f:
        json.dump({"x_min": a.x_min, "edge": a.edge, "gap": a.gap, "parts": placed}, f, indent=2)


if __name__ == "__main__":
    main()
