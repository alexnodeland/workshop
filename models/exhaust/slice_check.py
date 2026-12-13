"""Read the slicer's G-code back against build.py's own exemptions (python3 -I slice_check.py, from slice.sh).

  slice_check.py <report.json> <production slice dir> [<critical-supports slice dir>]

Each slice dir holds the 3MF Bambu Studio's command-line slicer exported (its G-code inside). The extrusions are
taken back to the installed frame through the 3MF's plate placement, then build.py's turn onto the roof, and
checked:

- The mapping: the first layer lands on the roof's footprint as build.py measured it (else nothing below is trusted).
- Bridges (the production slice): every bridge line runs across the ribs, along x, so no bridge is longer than the
  build's rib-to-rib span; or it is short (the keel's arch closes in lines of a few mm). Left to choose, the slicer
  bridged the two end channels of the floor over the stool strip along their 68 mm length (2026-12-12): slice.sh
  sets bridge_angle, and this holds it there.
- Over air (the production slice): no extrusion but a bridge lies over air for long, read from the G-code itself: a
  line is over air where nothing on the layer below lies within 0.4 mm of it. It may span the rib-to-rib distance
  along x, as a bridge does (the sill floor's strips close their edges that way), or any way for SHORT; or lie in the
  keel's arch or the bead's taper, which build.py already lets lean; or be the second layer, which overhangs the
  first only by the elephant's-foot compensation. Before the end walls' chamfer, the floor's first layer hung three of
  its wall loops over each end channel for 68 mm along y (the floors coupon showed the strands, 2026-12-12).
- Supports (the critical-regions slice, optional): Bambu Studio's own idea of where a support is critical touches the
  part only where build.py already lets a face be flatter than 45 degrees: the keel's arch and the bead's taper. Its
  ordinary supports prop the floors' bridges whatever bridge_no_support says (+57 g, identical with and without), so
  they prove nothing.
"""
import json
import math
import os
import re
import sys
import zipfile

SHORT = 12.0  # mm: a bridge line this short may run any way
CELL = 0.2    # mm: the grid the layers are drawn on, for the over-air check
REACH = 2     # cells: a line is held up by plastic this near it on the layer below (0.4 mm, about a line's width)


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


def moves(zf):
    """(feature, layer z, x0, y0, x1, y1) for every G1 that lays plastic along a path in the plate's G-code. A bare
    `G1 E.4` primes the nozzle where a travel ended, under whatever feature came last: it is not that feature."""
    name = next(n for n in zf.namelist() if re.fullmatch(r"Metadata/plate_\d+\.gcode", n))
    z, t, x, y = 0.0, None, 0.0, 0.0
    num = re.compile(r"([XYE])(-?[\d.]+)")
    for raw in zf.read(name).decode("ascii", "replace").splitlines():
        if raw.startswith("; Z_HEIGHT:"):
            z = float(raw.split(":")[1])
        elif raw.startswith("; FEATURE:"):
            t = raw.split(":", 1)[1].strip()
        elif raw.startswith(("G0 ", "G1 ")):
            w = dict(num.findall(raw.split(";")[0]))
            x0, y0 = x, y
            x, y = float(w.get("X", x)), float(w.get("Y", y))
            if t and float(w.get("E", 0)) > 0 and ("X" in w or "Y" in w):  # not the prime after a travel
                yield t, z, x0, y0, x, y


def over_air(ms, rot, exempt, span):
    """Runs of non-bridge extrusion with nothing on the layer below within REACH cells. Returns the runs that break
    the rule (feature, length, degrees off x, z, midpoint x, y), how many runs there were, and how many were allowed.
    The second layer is not judged: it overhangs the first only by the elephant's-foot compensation."""
    layers = {}
    for t, z, x0, y0, x1, y1 in ms:
        layers.setdefault(z, []).append((t, x0, y0, x1, y1))

    def points(x0, y0, x1, y1, step):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        return [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]

    bad, n_runs, held, below = [], 0, 0, None
    for i, z in enumerate(sorted(layers)):
        here = {(round(x / CELL), round(y / CELL)) for _t, *m in layers[z] for x, y in points(*m, CELL)}
        if i >= 2:
            near = {(a + da, c + dc) for a, c in below for da in range(-REACH, REACH + 1)
                    for dc in range(-REACH, REACH + 1)}
            for t, x0, y0, x1, y1 in layers[z]:
                if t == "Bridge":
                    continue
                run = []
                for x, y in points(x0, y0, x1, y1, 0.5) + [(None, None)]:
                    if x is not None and (round(x / CELL), round(y / CELL)) not in near and not exempt(x, y, z):
                        run.append((x, y))
                        continue
                    if len(run) > 1:
                        dx, dy = run[-1][0] - run[0][0], run[-1][1] - run[0][1]
                        ln = math.hypot(dx, dy)
                        off = math.degrees(math.acos(min(1.0, abs(dx * rot[0][0] + dy * rot[1][0]) / ln)))
                        if ln >= 5.0:
                            n_runs += 1
                            if ln <= SHORT or (off <= 5.0 and ln <= span):
                                held += 1
                            else:
                                bad.append((t, ln, off, z, (run[0][0] + run[-1][0]) / 2, (run[0][1] + run[-1][1]) / 2))
                    run = []
        below = here
    return bad, n_runs, held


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
    report, prod = sys.argv[1], sys.argv[2]
    crit = sys.argv[3] if len(sys.argv) > 3 else None
    s = json.load(open(report))["parts"]["window-vent"]["slicer"]
    zmax, fails = s["zmax"], []

    def installed(to_print, x, y, z):
        """A plate point back to the installed frame: the 3MF's placement undone, then build.py's from_print."""
        q = apply(to_print, [x, y, z])
        return q[0], -q[1], zmax - q[2]

    def say(name, ok, detail):
        print(("PASS " if ok else "FAIL ") + name + " - " + detail)
        if not ok:
            fails.append(name)

    def read(slice_dir, label):
        """The slice's extruding moves and its plate-to-print transform, once its first layer is seen to land on the
        roof's footprint: the proof that the G-code is read back to the installed frame the right way round."""
        zf, tp = load(slice_dir)
        ms = list(moves(zf))
        z1 = min(m[1] for m in ms)
        first = [installed(tp, m[4], m[5], m[1]) for m in ms if m[1] == z1]
        bx = [min(p[0] for p in first), max(p[0] for p in first), min(p[1] for p in first), max(p[1] for p in first)]
        ok = all(abs(a - b) < 2.0 for a, b in zip(bx, s["bed"]))
        say(f"slice ({label}): its first layer lands on the roof's footprint, read back to the installed frame", ok,
            "x %.1f..%.1f, y %.1f..%.1f; the roof %.1f..%.1f, %.1f..%.1f" % (*bx, *s["bed"]))
        if not ok:
            sys.exit(1)
        return ms, tp

    ms, tp = read(prod, "production")

    rot = [r[:2] for r in tp[:2]]
    long_off, n = [], 0
    for t, z, x0, y0, x1, y1 in ms:
        if t != "Bridge":
            continue
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 3.0:
            continue
        n += 1
        ix = dx * rot[0][0] + dy * rot[1][0]  # the line's x in the print frame, which is the installed x
        off = math.degrees(math.acos(min(1.0, abs(ix) / ln)))
        if off > 5.0 and ln > SHORT:
            long_off.append((ln, off, installed(tp, (x0 + x1) / 2, (y0 + y1) / 2, z)))
    say("slice: every bridge runs across the ribs (within 5 degrees of x), or is shorter than %.0f mm" % SHORT,
        not long_off, "%d bridge lines; %d long and off x" % (n, len(long_off)) + "".join(
            " (%.0f mm, %.0f deg, at %.0f, %.0f, %.0f)" % (ln, off, *q) for ln, off, q in long_off[:3]))

    k, b = s["keel"], s["bead"]

    def exempt(q):
        """Where build.py lets a face lean past 45 degrees: the keel's arch and the bead's taper (installed frame)."""
        x, y, z = q
        if k["x"][0] < x < k["x"][1] and k["y"][0] < y < k["y"][1] and z < k["z_max"]:
            return "keel"
        u, w = (x + z) / math.sqrt(2), ((x - z) - b["c_ax"]) / math.sqrt(2)
        if b["u"][0] - 1.5 < u < b["u"][1] + 1.5 and b["r"][0] - 1.5 < math.hypot(w, y - b["y_c"]) < b["r"][1] + 1.5:
            return "bead"
        return None

    span = s["bridge"] + 1.0
    bad, n_runs, held = over_air(ms, rot, lambda x, y, z: exempt(installed(tp, x, y, z)), span)
    say("slice: nothing but a bridge lies over air, but along x for at most the rib-to-rib %.1f mm, or for %.0f mm any "
        "way, or in the keel's arch or the bead's taper" % (span, SHORT), not bad,
        "%d runs over air, %d of them allowed" % (n_runs, held) + "".join(
            " (%s, %.0f mm, %.0f deg off x, at %.0f, %.0f, %.0f)" % (f, ln, off, *installed(tp, mx, my, z))
            for f, ln, off, z, mx, my in sorted(bad, reverse=True, key=lambda r: r[1])[:3]))

    if crit:
        ms, tp = read(crit, "critical supports")

        hits, where = {"keel": 0, "bead": 0}, []
        for t, z, _x0, _y0, x1, y1 in ms:
            if t != "Support interface":
                continue
            q = installed(tp, x1, y1, z)
            e = exempt(q)
            if e:
                hits[e] += 1
            else:
                where.append(q)
        say("slice: the slicer's critical supports touch only the keel's arch and the bead's taper", not where,
            "contacts: keel %d, bead %d, elsewhere %d" % (hits["keel"], hits["bead"], len(where)) + "".join(
                " (%.0f, %.0f, %.0f)" % q for q in where[:4]))
    sys.exit(1 if fails else 0)


main()
