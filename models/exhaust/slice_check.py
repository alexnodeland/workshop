"""Read the slicer's G-code back, for every part slice.sh slices (python3 -I slice_check.py, from slice.sh).

  slice_check.py <report.json> <part> <production slice dir> [<critical-supports slice dir>]

Each slice dir holds the 3MF Bambu Studio's command-line slicer exported (its G-code inside). The extrusions are
taken back to the STL's own frame through the 3MF's plate placement, and checked:

- Arcs: the G-code lays no plastic in G2 or G3 moves, which this does not read (slice.sh leaves arc fitting off).
- The mapping: the first layer lands on the part's footprint as build.py measured it (else nothing below is trusted).
- Over air (the production slice): nothing is laid over air for more than OVER_AIR_MAX, bridges included, whichever
  way it runs. STANDARDS.md: nothing flat wider than 8 mm prints over air. A point of a path is over air where
  nothing on the layer below lies within 0.4 mm of it; consecutive moves are joined into one path, so a run is
  measured along the path however the slicer cut it into segments, and the 0.4 mm at each end is added back. The
  second layer is not judged: it overhangs the first only by the elephant's-foot compensation.
  No place is exempt. Two earlier versions of this check let the failure through: the first judged only the bridges'
  direction, so a 23.5 mm bridge from rib to rib passed (and strung, twice); the second let any run span the ribs
  along x, and exempted the keel's arch, where six wall loops ran 46 to 52 mm along the keel over air.
- Supports (the critical-regions slice, the vent only): Bambu Studio's own idea of where a support is critical
  touches the part only in the places build.py names (report.json's slicer.supports). Its ordinary supports prop
  every ceiling whatever bridge_no_support says, so they prove nothing.
"""
import json
import math
import os
import re
import sys
import zipfile

OVER_AIR_MAX = 8.0  # mm: STANDARDS.md, "nothing flat wider than 8 mm prints over air"
CELL = 0.2          # mm: the grid the layers are drawn on
REACH = 2           # cells: a point is held up by plastic this near it on the layer below (0.4 mm, a line's width)
STEP = 0.5          # mm: a path is sampled this often
NOTE = 3.0          # mm: runs this long are counted, for the report


def transforms(model_xml):
    """The 3MF's component (volume) and build item transforms, as 3 x 4 row-vector matrices."""
    def grab(tag):
        m = re.search(r"<%s\b[^>]*\btransform=\"([^\"]+)\"" % tag, model_xml)
        if not m:
            sys.exit("slice_check: no <%s transform> in the 3MF" % tag)
        v = [float(x) for x in m.group(1).split()]
        return [v[0:3], v[3:6], v[6:9], v[9:12]]
    return grab("component"), grab("item")


def apply(m, p):
    return [p[0] * m[0][k] + p[1] * m[1][k] + p[2] * m[2][k] + m[3][k] for k in range(3)]


def invert(m):
    """The inverse of a rotation-and-translation in row-vector form: p = q R + t, so q = (p - t) R^T."""
    r, t = m[:3], m[3]
    rt = [[r[j][i] for j in range(3)] for i in range(3)]
    nt = [-sum(t[j] * rt[j][k] for j in range(3)) for k in range(3)]
    return rt + [nt]


def paths(zf):
    """(feature, layer z, [(x, y), ...]) for every unbroken path of plastic in the plate's G-code: consecutive G1
    moves that extrude, joined end to end. A travel, a retraction with a move, a new feature or a new layer ends a
    path. A bare `G1 E.4` primes the nozzle where a travel ended: it is no path. Returns the paths and how many G2 or
    G3 moves extrude (this reads none of them)."""
    name = next(n for n in zf.namelist() if re.fullmatch(r"Metadata/plate_\d+\.gcode", n))
    z, t, x, y = 0.0, None, 0.0, 0.0
    num = re.compile(r"([XYE])(-?[\d.]+)")
    out, cur, arcs = [], None, 0

    def close():
        nonlocal cur
        if cur and len(cur[2]) > 1:
            out.append(cur)
        cur = None

    for raw in zf.read(name).decode("ascii", "replace").splitlines():
        if raw.startswith("; Z_HEIGHT:"):
            close()
            z = float(raw.split(":")[1])
        elif raw.startswith("; FEATURE:"):
            close()
            t = raw.split(":", 1)[1].strip()
        elif raw.startswith(("G2 ", "G3 ")):
            close()
            w = dict(num.findall(raw.split(";")[0]))
            arcs += float(w.get("E", 0)) > 0
            x, y = float(w.get("X", x)), float(w.get("Y", y))
        elif raw.startswith(("G0 ", "G1 ")):
            w = dict(num.findall(raw.split(";")[0]))
            x0, y0 = x, y
            x, y = float(w.get("X", x)), float(w.get("Y", y))
            if "X" not in w and "Y" not in w:
                continue                                  # a prime, a retraction or a lift in place
            if t and float(w.get("E", 0)) > 0:
                if cur is None:
                    cur = (t, z, [(x0, y0)])
                cur[2].append((x, y))
            else:
                close()
    close()
    return out, arcs


def cells(pts, step):
    """Points along a path every step, with the length walked to each."""
    s, out = 0.0, []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        ln = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(math.ceil(ln / step)))
        for i in range(n):
            out.append((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, s + ln * i / n))
        s += ln
    out.append((pts[-1][0], pts[-1][1], s))
    return out


def over_air(ps):
    """Every run of a path with nothing on the layer below within REACH cells: (span, feature, z, x, y at its
    middle), the span being the run's length along the path plus the reach at each end. From the third layer up."""
    layers = {}
    for t, z, pts in ps:
        layers.setdefault(z, []).append((t, pts))
    near = [(da, dc) for da in range(-REACH, REACH + 1) for dc in range(-REACH, REACH + 1)]
    near.sort(key=lambda d: abs(d[0]) + abs(d[1]))
    runs, below = [], None
    for i, z in enumerate(sorted(layers)):
        if i >= 2:
            for t, pts in layers[z]:
                run = []
                for x, y, s in cells(pts, STEP) + [(None, None, None)]:
                    if x is not None:
                        a, c = round(x / CELL), round(y / CELL)
                        if not any((a + da, c + dc) in below for da, dc in near):
                            run.append((x, y, s))
                            continue
                    if len(run) > 1:
                        span = run[-1][2] - run[0][2] + 2 * REACH * CELL
                        if span >= NOTE:
                            mid = run[len(run) // 2]
                            runs.append((span, t, z, mid[0], mid[1]))
                    run = []
        below = {(round(x / CELL), round(y / CELL)) for _t, pts in layers[z] for x, y, _s in cells(pts, CELL)}
    return runs


def load(slice_dir):
    """The 3MF's zip and the transform from the plate back to build.py's print frame (the STL's own coordinates):
    the volume holds the mesh centred and its component transform puts it back where the STL had it, so the
    object's frame is the STL's, and the build item places the object on the plate."""
    path = next(os.path.join(slice_dir, n) for n in os.listdir(slice_dir) if n.endswith(".3mf"))
    zf = zipfile.ZipFile(path)
    comp, item = transforms(zf.read("3D/3dmodel.model").decode("utf-8", "replace"))
    if any(abs(comp[i][j] - (i == j)) > 1e-6 for i in range(3) for j in range(3)):
        sys.exit("slice_check: the volume is turned inside its object; this reading assumes it only moves")
    return zf, invert(item)


def main():
    report, part, prod = sys.argv[1], sys.argv[2], sys.argv[3]
    crit = sys.argv[4] if len(sys.argv) > 4 else None
    s = json.load(open(report))["parts"][part]["slicer"]
    fails = []

    def say(name, ok, detail):
        print(("PASS " if ok else "FAIL ") + name + " - " + detail)
        if not ok:
            fails.append(name)

    def read(slice_dir, label):
        """The slice's paths and its plate-to-print transform, once it is seen to hold no arcs and its first layer
        to land on the part's footprint: the proof that the G-code is read back to the STL's frame."""
        zf, tp = load(slice_dir)
        ps, arcs = paths(zf)
        say(f"slice ({label}): no plastic is laid in arcs (G2, G3), which this does not read", arcs == 0,
            "%d arc moves extrude" % arcs)
        z1 = min(p[1] for p in ps)
        first = [apply(tp, [x, y, z1]) for p in ps if p[1] == z1 for x, y in p[2]]
        bx = [min(p[0] for p in first), max(p[0] for p in first), min(p[1] for p in first), max(p[1] for p in first)]
        ok = all(abs(a - b) < 2.0 for a, b in zip(bx, s["footprint"]))
        say(f"slice ({label}): its first layer lands on the part's footprint, read back to the STL's frame", ok,
            "x %.1f..%.1f, y %.1f..%.1f; the footprint %.1f..%.1f, %.1f..%.1f" % (*bx, *s["footprint"]))
        if arcs or not ok:
            sys.exit(1)
        return ps, tp

    ps, tp = read(prod, "production")
    runs = sorted(over_air(ps), reverse=True)
    bad = [r for r in runs if r[0] > OVER_AIR_MAX]
    kinds = {}
    for r in bad:
        kinds[r[1]] = kinds.get(r[1], 0) + 1

    def where(r):
        return "%s, %.1f mm, at %.0f, %.0f, %.1f" % (r[1], r[0], *apply(tp, [r[3], r[4], r[2]]))

    say("slice: nothing is laid over air for more than %.0f mm, bridges included (STANDARDS.md)" % OVER_AIR_MAX,
        not bad, "%d runs of %.0f mm or more over air, the longest %s; %d over %.0f mm" % (
            len(runs), NOTE, "(%s)" % where(runs[0]) if runs else "none", len(bad), OVER_AIR_MAX)
        + "".join(": %d %s" % (n, k) for k, n in sorted(kinds.items()))
        + "".join(" (%s)" % where(r) for r in bad[1:4]))

    if crit:
        ps, tp = read(crit, "critical supports")
        zmax, places = s["zmax"], s["supports"]

        def place(x, y, z):
            """Which of build.py's named places a plate point is in, in the installed frame (build.py's from_print)."""
            q = apply(tp, [x, y, z])
            q = (q[0], -q[1], zmax - q[2])
            for name, p in places.items():
                if "box" in p:
                    if all(lo < v < hi for v, (lo, hi) in zip(q, p["box"])):
                        return name
                else:                                     # a ring round the tube: along its axis, and its radius
                    u, w = (q[0] + q[2]) / math.sqrt(2), ((q[0] - q[2]) - p["c_ax"]) / math.sqrt(2)
                    if p["u"][0] - 1.5 < u < p["u"][1] + 1.5 and (
                            p["r"][0] - 1.5 < math.hypot(w, q[1] - p["y_c"]) < p["r"][1] + 1.5):
                        return name
            return None

        hits, stray = {name: 0 for name in places}, []
        for t, z, pts in ps:
            if t != "Support interface":
                continue
            name = place(*pts[-1], z)
            if name:
                hits[name] += 1
            else:
                q = apply(tp, [*pts[-1], z])
                stray.append((q[0], -q[1], zmax - q[2]))
        say("slice: the slicer's critical supports touch only " + (" and ".join(places) or "nothing"), not stray,
            "contacts: " + ", ".join("%s %d" % kv for kv in hits.items()) + ", elsewhere %d" % len(stray)
            + "".join(" (%.0f, %.0f, %.0f)" % q for q in stray[:4]))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
