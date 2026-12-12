# Window vent for 100 mm (4-inch) flexible duct, with the duct running down the wall. A slim slot lies on the sill of
# a double-hung window, under the lower sash, which closes down onto it. Room-side of the sash it crosses the stool
# strip, then drops in front of the strip's edge into a tube leaning 45 degrees to the left, which ends in the cuff
# the duct slides over. The duct's weight hangs almost straight down, close to the wall, and the tube's axis passes
# through the middle of the slot, so the duct neither levers the vent off the sill nor twists it. A grate across
# the mouth keeps animals out. Run: freecadcmd build.py (from this folder). Checks go to out/report.json; any failure
# exits 1.
#
# Frame (installed): x across the window, centred, positive to the right as seen from the room; y outward, 0 at the
# closed sash's room-side face (negative is into the room); z up from the sill under the sash. The files are written
# lying on the slot's left end, as they print: installed x becomes height, so every side profile prints as walls.
import json
import math
import os
import sys
import traceback

import FreeCAD as App
import Mesh
import MeshPart
import Part

V = App.Vector
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
S2 = math.sqrt(2)


def env(name, default):
    return float(os.environ.get(name, default))


# --- The window (measured or chosen; README says which) ---
SASH_T = env("SASH_T", 35.0)          # the lower sash's thickness, measured
STOOL_STEP = env("STOOL_STEP", 9.5)   # the stool strip at the sash's room-side face stands 3/8 in above the sill
OAK_D = env("OAK_D", 51.0)            # the stool strip, from the sash's face to its front edge (2 in, ruler photo)
SILL_DEPTH = env("SILL_DEPTH", 105.0)  # sash's room-side face to the storm window's frame (scaled from a ruler photo)
SASH_SLOP = 3.0                       # the sash may close up to this far room-side of the strip's edge

# --- The vent ---
SLOT_H = env("SLOT_H", 31.75)         # 1 1/4 in: the slot's outside height, how far the sash stays open
SLOT_W = env("SLOT_W", 240.0)         # also the print's height, lying on its end (the X2D takes 261)
REACH = env("REACH", 12.0)            # the mouth stops this far past the sash's outside face
TURN_MIN = 40.0                       # room left before the storm frame for the air to turn up and out
WALL = env("WALL", 0.84)              # 2 lines: the lightest wall that prints; ribs carry the sash
HEEL_CLEAR = 0.5                      # the heel clears the stool strip, so the slot sits flat under the sash
ROOF_LEAD = 4.0                       # the roof stays low this far room-side of the sash's face (> SASH_SLOP)
ROOF_TOP = env("ROOF_TOP", 40.0)      # room-side of that the roof rises at 45 degrees to this, for the turn down
OAK_GAP = env("OAK_GAP", 5.0)         # below the strip's top, nothing comes nearer its front edge than this
FOOT = 6.0                            # the drop's top-left stands on the bed this tall, not on a knife edge
B_LEN = 25.0                          # the drop's rectangular outlet becomes the round tube over this length
DROP_HALF_Y = 35.0                    # the outlet's half-depth: its left edge must stay inside the tube's circle

# --- The cuff: sized from the duct's nominal bore, the same sizes as the printed adapter at the printer ---
DUCT_ID = env("DUCT_ID", 100.0)       # 100 mm / 4-inch flexible duct, nominal bore
COLLAR_OD = DUCT_ID - 3.0             # slides into the duct with room for a hose clamp to close it
BEAD_OD = DUCT_ID + 1.0               # 1 mm over the bore, so the duct stretches over it and grips
COLLAR_WALL = env("COLLAR_WALL", 2.0)  # under a hose clamp
COLLAR_ID = COLLAR_OD - 2 * COLLAR_WALL
CLAMP_L = 26.0                        # at least this much straight tube behind the bead's front, for the clamp
BEAD_L = 3.0                          # the bead at the very end: square in front (it starts the print on the bed)

# --- Inside the slot ---
RIB_T = env("RIB_T", 1.2)             # ribs carry the sash's weight and keep the roof from sagging
RIBS = int(env("RIBS", 3))            # evenly across the slot; each crosses the slot's mid-height at 45 degrees
SLAT_T = 0.84                         # grate slats: 2 lines
GAP_MAX = 5.0                         # a house mouse passes about 6 mm
GRATE_L = 5.0                         # the slats' depth at the mouth
AREA_MIN = 4000.0                     # mm2: the narrowest passage may not be smaller than this (README)
COUPON_L = 20.0                       # the coupon: the bead and the clamp's band, enough to try the duct on

# --- Derived ---
XR = SLOT_W / 2
RIB_X = [-XR + SLOT_W * (k + 1) / (RIBS + 1) for k in range(RIBS)]
HEEL_Z = STOOL_STEP + HEEL_CLEAR      # the underside room-side of y = 0
MOUTH_Y = SASH_T + REACH
Y_R = -ROOF_LEAD                      # the roof starts to rise here
Y_TOP = Y_R - (ROOF_TOP - SLOT_H)     # and reaches ROOF_TOP here
FLOOR_LEAD = WALL * (S2 - 1)          # shifts the inside of a 45-degree ramp so the wall stays WALL thick
R_O, R_B, R_I = COLLAR_OD / 2, BEAD_OD / 2, COLLAR_ID / 2
Y_GAP = -(OAK_D + OAK_GAP)
Y_C = Y_GAP - R_B                     # the tube's axis, in y: the bead's back on Y_GAP
Y_DB, Y_DF = Y_C + DROP_HALF_Y, Y_C - DROP_HALF_Y  # the drop's back and front faces
E = V(1, 0, 1).normalize()            # up along the tube, away from the duct
F = V(1, 0, -1).normalize()           # across the tube, in the wall's plane
C_AX = -SLOT_H / 2                    # the tube's axis, x - z = C_AX: through the slot's middle (x 0, mid-height)
C_R = C_AX + R_O * S2                 # the drop's right side, x - z = C_R: the tube's right side carried up
# The outlet's left edge sits inside the tube's circle at the outlet's top and bottom (y +-DROP_HALF_Y), inside and
# out, so the walls only widen from it to the tube: a narrowing there would face down past 45 degrees as it prints.
W_L_IN = -math.sqrt(R_I ** 2 - (DROP_HALF_Y - WALL) ** 2) + 0.4
W_L = W_L_IN - WALL
# The drop's left side, x + z = H_C, is square to the tube; place it so the outlet's top-left corner is at HEEL_Z.
H_C = 2 * (HEEL_Z + W_L / S2) + C_AX
U_OUT = H_C / S2                      # positions along the tube's axis (E), from the origin's projection
U_IN = U_OUT + WALL
U_C = U_OUT - B_LEN                   # where the tube is round
U_F = S2 * (-XR - C_AX / 2) + R_B     # the cuff's free end: the bead's rim just reaches the slot's left end (bed)


def axis_pt(u, w=0.0, y=None):
    """A point on the tube's frame: u along its axis, w across it (F), y outward."""
    return V(u / S2 + C_AX / 2, Y_C if y is None else y, u / S2 - C_AX / 2) + F * w


class Report:
    def __init__(self, name):
        os.makedirs(OUT, exist_ok=True)
        self.name = name
        self.data = {"build": name, "checks": [], "parts": {}}
        stale = os.path.join(OUT, name + ".json")
        if os.path.exists(stale):
            os.remove(stale)

    def check(self, name, ok, detail=""):
        self.data["checks"].append({"check": name, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + (" - " + detail if detail else ""))
        return ok

    def part(self, name, **dims):
        self.data["parts"][name] = dims

    def finish(self):
        with open(os.path.join(OUT, self.name + ".json"), "w") as f:
            json.dump(self.data, f, indent=2)
        failed = [c["check"] for c in self.data["checks"] if not c["ok"]]
        if failed:
            print(f"{self.name}: {len(failed)} check(s) failed")
            sys.stdout.flush()
            sys.exit(1)
        print(f"{self.name}: all checks pass")
        sys.stdout.flush()


def poly(pts):
    return Part.makePolygon(pts + [pts[0]])


def pent(y, z0, z1, inset=0.0):
    """The slot's section at y, outside (inset 0) or inside (inset WALL): floor z0, roof z1, square at the left
    end, pointed at the right end with two 45-degree faces, so the inside never has a ceiling as it prints."""
    zm = (z0 + z1) / 2
    zf, zr = z0 + inset, z1 - inset
    xl, apex = -XR + inset, XR - inset * S2
    xa = XR - zm - inset * S2 + zf
    xb = XR + zm - inset * S2 - zr
    return poly([V(xl, y, zf), V(xa, y, zf), V(apex, y, zm), V(xb, y, zr), V(xl, y, zr)])


def prism_y(wire, y1):
    y0 = wire.Vertexes[0].Point.y
    return Part.Face(wire).extrude(V(0, y1 - y0, 0))


def loft(w0, w1):
    return Part.makeLoft([w0, w1], True, True)


def xz_prism(pts, y0, y1):
    return Part.Face(poly([V(x, y0, z) for x, z in pts])).extrude(V(0, y1 - y0, 0))


def fuse_all(shapes):
    s = shapes[0]
    for t in shapes[1:]:
        s = s.fuse(t)
    return s.removeSplitter()


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(r, u0, u1):
    return Part.makeCylinder(r, u1 - u0, axis_pt(u0), E)


def rr_lengths(a, b, r):
    side, top, arc = 2 * (b - r), 2 * (a - r), math.pi * r / 2
    return [side, arc, top, arc, side, arc, top, arc]


def rr_wire(u, wc, a, b, r):
    """A rounded rectangle square to the tube at u, centred at w = wc, y = Y_C (half-sizes a across, b in y): 8
    edges, counter-clockwise in (w, y), starting at the bottom of its right side, to loft edge for edge with
    circle_wire()."""
    def p(w, y):
        return axis_pt(u, wc + w, Y_C + y)

    def arc(c, a0):
        return Part.Arc(*[p(c[0] + r * math.cos(a0 + t), c[1] + r * math.sin(a0 + t))
                          for t in (0, math.pi / 4, math.pi / 2)]).toShape()

    def line(p0, p1):
        return Part.LineSegment(p(*p0), p(*p1)).toShape()

    return Part.Wire([line((a, -(b - r)), (a, b - r)), arc((a - r, b - r), 0),
                      line((a - r, b), (-(a - r), b)), arc((-(a - r), b - r), math.pi / 2),
                      line((-a, b - r), (-a, -(b - r))), arc((-(a - r), -(b - r)), math.pi),
                      line((-(a - r), -b), (a - r, -b)), arc((a - r, -(b - r)), 3 * math.pi / 2)])


def circle_wire(u, rad, a, b, r):
    """The tube's circle at u split into 8 arcs in the proportions of rr_wire(a, b, r)'s edges, the first centred on
    +w, so a ruled loft maps side to side and corner to corner."""
    lens = rr_lengths(a, b, r)
    tot = sum(lens)
    ang = [-math.pi * lens[0] / tot]
    for ln in lens:
        ang.append(ang[-1] + 2 * math.pi * ln / tot)

    def p(t):
        return axis_pt(u, rad * math.cos(t), Y_C + rad * math.sin(t))

    return Part.Wire([Part.Arc(p(ang[k]), p((ang[k] + ang[k + 1]) / 2), p(ang[k + 1])).toShape() for k in range(8)])


def outlet(inset):
    """The drop's outlet rectangle (w from W_L to R_O, y within DROP_HALF_Y), and its corner radius."""
    w0, w1 = W_L + inset, R_O - inset
    return (w0 + w1) / 2, (w1 - w0) / 2, DROP_HALF_Y - inset, 3.0 - inset


def meet(p0, d0, p1, d1):
    """Where the lines p0 + s d0 and p1 + t d1 cross, in (x, z)."""
    den = d0[0] * d1[1] - d0[1] * d1[0]
    s = ((p1[0] - p0[0]) * d1[1] - (p1[1] - p0[1]) * d1[0]) / den
    return (p0[0] + s * d0[0], p0[1] + s * d0[1])


def inset_poly(pts, d):
    """A clockwise polygon in (x, z) with every edge moved d inward (its corners where the moved edges cross)."""
    n = len(pts)
    lines = []
    for i in range(n):
        (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % n]
        ln = math.hypot(x1 - x0, z1 - z0)
        nx, nz = (z1 - z0) / ln, -(x1 - x0) / ln          # to the right of travel: inside, for clockwise
        lines.append(((x0 + nx * d, z0 + nz * d), (x1 - x0, z1 - z0)))
    return [meet(*lines[i - 1], *lines[i]) for i in range(n)]


def drop_section(inset):
    """The drop's section in (x, z), outside (inset 0) or inside: its top the roof; its right side the tube's right
    side carried up; its lower left the outlet, square to the tube; its upper left a slope from the outlet's top
    corner up to a foot on the slot's left end, so it starts on the bed as it prints (a top edge ending in air
    would start a layer in mid-air, and a knife edge on the bed is too thin to print). Clockwise from the top
    left."""
    apex = ((H_C + C_R) / 2, (H_C - C_R) / 2)
    pts = [(-XR, ROOF_TOP), (C_R + ROOF_TOP, ROOF_TOP), apex, (H_C - HEEL_Z, HEEL_Z), (-XR, ROOF_TOP - FOOT)]
    return inset_poly(pts, inset) if inset else pts


def clip_above(pts, zs):
    """The part of a polygon in (x, z) above z = zs (Sutherland-Hodgman against one line)."""
    out = []
    for i in range(len(pts)):
        p, q = pts[i - 1], pts[i]
        if (p[1] >= zs) != (q[1] >= zs):
            t = (zs - p[1]) / (q[1] - p[1])
            out.append((p[0] + t * (q[0] - p[0]), zs))
        if q[1] >= zs:
            out.append(q)
    return out


def outer_envelope():
    slot = prism_y(pent(HEEL_Z, 0, SLOT_H), MOUTH_Y)
    ramp = loft(pent(0.0, HEEL_Z, SLOT_H), pent(HEEL_Z, 0, SLOT_H))   # off the strip at 45 degrees, outward of y 0
    throat = prism_y(pent(Y_R, HEEL_Z, SLOT_H), 0.0)
    rise = loft(pent(Y_TOP, HEEL_Z, ROOF_TOP), pent(Y_R, HEEL_Z, SLOT_H))
    oak = prism_y(pent(Y_DB, HEEL_Z, ROOF_TOP), Y_TOP)
    drop = xz_prism(drop_section(0), Y_DF, Y_DB)
    wc, a, b, r = outlet(0)
    trans = loft(rr_wire(U_OUT, wc, a, b, r), circle_wire(U_C, R_O, a, b, r))
    tube = cyl(R_O, U_F + BEAD_L, U_C)
    bead = cyl(R_B, U_F, U_F + BEAD_L)
    return fuse_all([slot, ramp, throat, rise, oak, drop, trans, tube, bead]), trans


def passage():
    """The air's space. The pieces meet face to face: a sliver of overlap between near-tangent faces once left a
    skin across the bore."""
    w = WALL
    slot = prism_y(pent(FLOOR_LEAD + HEEL_Z, 0, SLOT_H, w), MOUTH_Y + 1)
    ramp = loft(pent(FLOOR_LEAD, HEEL_Z, SLOT_H, w), pent(FLOOR_LEAD + HEEL_Z, 0, SLOT_H, w))
    y_ri = Y_R - FLOOR_LEAD
    y_ti = y_ri - (ROOF_TOP - SLOT_H)
    throat = prism_y(pent(y_ri, HEEL_Z, SLOT_H, w), FLOOR_LEAD)
    rise = loft(pent(y_ti, HEEL_Z, ROOF_TOP, w), pent(y_ri, HEEL_Z, SLOT_H, w))
    oak = prism_y(pent(Y_DB + w, HEEL_Z, ROOF_TOP, w), y_ti)
    sec = drop_section(w)
    funnel = xz_prism(sec, Y_DF + w, Y_DB - w)
    front = xz_prism(clip_above(sec, HEEL_Z + w), Y_DB - w, Y_DB + w)  # through the drop's back wall
    wc, a, b, r = outlet(w)
    trans = loft(rr_wire(U_IN, wc, a, b, r), circle_wire(U_C, R_I, a, b, r))
    bore = cyl(R_I, U_F - 1, U_C)
    return fuse_all([slot, ramp, throat, rise, oak, front, funnel, trans, bore]), trans


def fin45(c, t, y0, y1):
    """A rib or grate bar: the slab between the planes x - z = c -+ t*sqrt(2)/2 (t thick), from y0 to y1. At 45
    degrees it grows from the wall below it as it prints, never over air."""
    h = t * S2 / 2
    return xz_prism([(c - h - 50, -50), (c + h - 50, -50), (c + h + 100, 100), (c - h + 100, 100)], y0, y1)


def slat_zs():
    """Heights of the grate's slats across the mouth, evenly spaced, so the gaps hold no circle GAP_MAX across. They
    run the slot's width and print as walls; the ribs, carried to the mouth, brace them every 40 mm."""
    h = SLOT_H - 2 * WALL
    n = 1
    while (h - n * SLAT_T) / (n + 1) > GAP_MAX - 0.4:
        n += 1
    gap = (h - n * SLAT_T) / (n + 1)
    return [WALL + gap * (k + 1) + SLAT_T * (k + 0.5) for k in range(n)], gap


def build():
    outer, otrans = outer_envelope()
    inner, itrans = passage()
    shell = outer.cut(inner)
    ribs = [fin45(x - SLOT_H / 2, RIB_T, Y_R, MOUTH_Y) for x in RIB_X]
    cs, gap = slat_zs()
    bars = [box(-XR, XR, MOUTH_Y - GRATE_L, MOUTH_Y, z - SLAT_T / 2, z + SLAT_T / 2) for z in cs]
    fins = fuse_all(ribs + bars).common(inner)
    vent = shell.fuse(fins).removeSplitter()
    air = inner.cut(fins).common(box(-XR - 1, XR + 1, -400, MOUTH_Y, -400, 200))
    return vent, inner, air, otrans, itrans, cs, gap


def to_print(s):
    """Lie it on the slot's left end: installed x becomes height."""
    t = s.copy()
    t.rotate(V(0, 0, 0), V(0, 1, 0), -90)
    t.translate(V(0, 0, -t.BoundBox.ZMin))
    return t


def export(rep, label, s, name, step=True):
    stl = os.path.join(OUT, name + ".stl")
    m = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.15, Relative=False)
    m.write(stl)
    rep.check(f"{label}: STL one watertight body", Mesh.Mesh(stl).isSolid() and m.countComponents() == 1)
    if step:
        s.exportStep(os.path.join(OUT, name + ".step"))
    return m


def overhang(m, limit_deg=45.0, tol_deg=1.0):
    """Area of faces off the bed tilted less than limit_deg - tol_deg from horizontal while facing down, and the
    smallest such tilt found (a ceiling is 0, a wall 90)."""
    flattest, area = 90.0, 0.0
    for f in m.Facets:
        n = f.Normal
        if n.z >= 0 or min(p[2] for p in f.Points) < 0.05:
            continue  # facing up, or on the bed
        tilt = math.degrees(math.acos(min(1.0, -n.z)))
        flattest = min(flattest, tilt)
        if tilt < limit_deg - tol_deg:
            area += f.Area
    return area, flattest


def local_minima(m, bed=0.05, eps=1e-3):
    """Mesh vertices off the bed with no lower neighbour, among faces that look down and none that looks up: where a
    layer would start in mid-air. Every face can be 45 degrees and still meet in a downward ridge; the overhang
    check can't see that. (A rib's foot on the floor below it has an upward face beside it, and stands.)"""
    pts, facets = m.Topology
    nb = [set() for _ in pts]
    down, up = [False] * len(pts), [False] * len(pts)
    for k, (a, b, c) in enumerate(facets):
        nb[a].update((b, c))
        nb[b].update((a, c))
        nb[c].update((a, b))
        nz = m.Facets[k].Normal.z
        for i in (a, b, c):
            down[i] = down[i] or nz < -0.1
            up[i] = up[i] or nz > 0.1
    return [pts[i] for i in range(len(pts))
            if pts[i].z > bed and down[i] and not up[i] and all(pts[j].z >= pts[i].z - eps for j in nb[i])]


def ridges(m, bed=0.05, limit_deg=45.0, tol_deg=1.0, turn_deg=30.0):
    """Downward ridges: convex edges off the bed whose two faces each pass the overhang check but turn through
    straight down between them (a 45-degree face meeting another facing the other way), along an edge flatter than
    45 degrees. A layer there hangs past the one below. Edges turning less than turn_deg are creases between the
    facets of one curved face, which the overhang check already judges. Returns (length, midpoint) per edge."""
    import numpy as np
    pts, facets = m.Topology
    P = np.array([[p.x, p.y, p.z] for p in pts])
    Fc = np.array(facets)
    N = np.cross(P[Fc[:, 1]] - P[Fc[:, 0]], P[Fc[:, 2]] - P[Fc[:, 0]])
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    lim = -math.cos(math.radians(limit_deg - tol_deg))
    ts = np.linspace(0.0, 1.0, 9)[:, None]
    seen, out = {}, []
    for fi, (a, b, c) in enumerate(Fc):
        for u, v, w in ((a, b, c), (b, c, a), (c, a, b)):
            key = (min(u, v), max(u, v))
            if key not in seen:
                seen[key] = (fi, w)
                continue
            fj, wj = seen.pop(key)
            n1, n2 = N[fi], N[fj]
            if min(P[u][2], P[v][2]) < bed or np.dot(P[wj] - P[u], n1) > -1e-6:
                continue  # on the bed, or not convex
            if np.dot(n1, n2) > math.cos(math.radians(turn_deg)):
                continue  # a crease, not a ridge
            arc = n1 * (1 - ts) + n2 * ts
            if (arc[:, 2] / np.linalg.norm(arc, axis=1)).min() >= lim:
                continue
            d = P[v] - P[u]
            ln = float(np.linalg.norm(d))
            if abs(d[2]) / ln < math.sin(math.radians(limit_deg - tol_deg)):
                out.append((ln, V(*((P[u] + P[v]) / 2))))
    return out


def slab(point, normal, t=0.2, r=400.0):
    n = V(normal).normalize()
    return Part.makeCylinder(r, t, point - n * (t / 2), n)


def area_on(air, point, normal, clip=None, t=0.2):
    s = air.common(slab(point, normal, t))
    if clip is not None:
        s = s.common(clip)
    return s.Volume / t


def main():
    rep = Report("report")
    vent, inner, air, otrans, itrans, cs, gap = build()
    big = 1000

    bb = vent.optimalBoundingBox()
    z_low = axis_pt(U_F, R_B).z
    rep.check("vent: valid, one solid; its passage one solid, open end to end",
              vent.isValid() and len(vent.Solids) == 1 and len(inner.Solids) == 1 and len(air.Solids) == 1,
              f"{len(vent.Solids)} solid(s), passage {len(inner.Solids)}, air {len(air.Solids)}")
    rep.check(f"vent: {SLOT_W:.0f} wide, {MOUTH_Y - (Y_C - R_B):.1f} deep, {ROOF_TOP - z_low:.1f} tall",
              abs(bb.XLength - SLOT_W) < 0.05 and abs(bb.YMax - MOUTH_Y) < 0.01 and abs(bb.YMin - (Y_C - R_B)) < 0.05
              and abs(bb.ZMax - ROOF_TOP) < 0.01 and abs(bb.ZMin - z_low) < 0.05,
              f"{bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f}")
    past = itrans.common(cyl(300, U_C - 1, U_OUT)).cut(otrans).Volume  # the inside starts a wall inside the drop
    rep.check("transition: the inside lies within the outside", past < 1.0, f"{past:.3f} mm3 outside")

    # Stand-ins of the window, each seated with zero overlap. The stool strip is solid all the way down: the wall
    # under its overhang was not measured, so the drop and the cuff stay room-side of its front edge.
    stand = {
        f"sash (closed onto the slot at {SLOT_H:.2f}, up to {SASH_SLOP:.0f} mm room-side)":
            box(-big, big, -SASH_SLOP, SASH_T, SLOT_H, big),
        f"stool strip ({STOOL_STEP:.1f} above the sill, {OAK_D:.0f} deep, solid below), with {OAK_GAP:.0f} mm "
        f"to spare in front": box(-big, big, -OAK_D - OAK_GAP, 0, -big, STOOL_STEP),
        "sill under the sash (z < 0)": box(-big, big, 0, big, -big, 0),
        f"storm window frame (y >= {SILL_DEPTH:.0f})": box(-big, big, SILL_DEPTH, big, -big, big),
    }
    for label, s in stand.items():
        v = vent.common(s).Volume
        rep.check(f"window: clears the {label}", v < 1e-6, f"{v:.4f} mm3")
    rep.check(f"window: {SILL_DEPTH - MOUTH_Y:.0f} mm from the mouth to the storm frame for the air to turn "
              f"(>= {TURN_MIN:.0f})", SILL_DEPTH - MOUTH_Y >= TURN_MIN)

    # The duct's pull: along the bore's axis, measured from the built bore, which should pass through the middle of
    # the slot the sash holds.
    bc = max(air.common(slab(axis_pt((U_F + U_C) / 2), E)).Solids, key=lambda t: t.Volume).CenterOfMass
    arm = abs((bc.x - bc.z) - (0 - SLOT_H / 2)) / S2
    rep.check("duct: the bore's axis passes through the slot's middle, so the duct's pull doesn't twist the vent",
              arm < 1.0, f"{arm:.2f} mm from the slot's centre; leaning 45 degrees left, its end "
                         f"{SLOT_H - axis_pt(U_F).z:.0f} mm below the slot's top")

    # The cuff.
    tube_l = U_C - U_F
    probe = cyl(R_I - 0.05, U_F, U_C)
    sleeve = cyl(R_B + 2, U_F + BEAD_L + 0.05, U_C - 0.05).cut(cyl(R_O + 0.05, U_F, U_C))
    ring = cyl(R_B, U_F + 0.05, U_F + BEAD_L - 0.05).cut(cyl(R_B - 0.05, U_F, U_F + BEAD_L))
    outside = cyl(R_B + 5, U_F - 1, U_C - 0.05).cut(cyl(R_B + 0.05, U_F - 2, U_C))
    v_probe, v_sleeve, v_out = (vent.common(s).Volume for s in (probe, sleeve, outside))
    rep.check(f"cuff: bore {COLLAR_ID:.0f} clear, collar {COLLAR_OD:.0f} behind a {BEAD_OD:.0f} bead, "
              f"{tube_l:.0f} mm of tube (>= {CLAMP_L:.0f})",
              v_probe < 1e-6 and v_sleeve < 1e-6 and v_out < 1e-6 and vent.common(ring).Volume > 0.95 * ring.Volume
              and tube_l >= CLAMP_L,
              f"bore {v_probe:.4f} mm3, behind the bead {v_sleeve:.4f} mm3, past the bead {v_out:.4f} mm3")

    # The grate: no opening holds a GAP_MAX circle (each gap shrunk by GAP_MAX / 2 vanishes).
    yg = MOUTH_Y - GRATE_L / 2
    sec = air.common(slab(V(0, yg, 0), V(0, 1, 0), 0.02))
    faces = [f for f in sec.Faces if abs(f.normalAt(0, 0).y) > 0.99 and f.CenterOfMass.y < yg]
    fits = 0
    for f in faces:
        try:
            o = f.makeOffset2D(-GAP_MAX / 2)
            if o.Area > 1e-3:
                fits += 1
        except Exception:
            pass  # the offset ate the whole opening
    rep.check(f"grate: {len(cs)} slats, gaps {gap:.2f} mm; no opening holds a {GAP_MAX:.0f} mm circle",
              fits == 0 and len(faces) >= len(cs) + 1, f"{len(faces)} openings, {fits} too big")

    # Air: each leg's free area across its own direction, ribs and bars taken out.
    in_drop = box(-big, big, Y_DF - 1, Y_DB, -big, big)        # the drop and the tube, not the slot
    in_funnel = in_drop.common(cyl(800, U_IN, U_IN + 900))      # the drop above its outlet
    up = box(-big, big, -big, big, 0, big)                      # the slot and the strip, not the tube below
    named = {
        "throat over the strip's edge": area_on(air, V(0, -2.0, 0), V(0, 1, 0), up),
        "slot under the sash": area_on(air, V(0, SASH_T / 2, 0), V(0, 1, 0), up),
        "grate": area_on(air, V(0, yg, 0), V(0, 1, 0), up),
        "over the strip": area_on(air, V(0, (Y_DB + Y_TOP) / 2, 0), V(0, 1, 0), up),
        "into the drop": area_on(air, V(0, Y_DB + 0.6, 0), V(0, 1, 0), up),
        "down the drop": area_on(air, V(0, 0, HEEL_Z / 2), V(0, 0, 1), in_funnel),
        "drop's outlet": area_on(air, axis_pt(U_IN - 0.6), E, in_drop),
        "round tube": area_on(air, axis_pt((U_C + U_F) / 2), E),
    }
    ys = [Y_DB + 2 + k * (MOUTH_Y - 1 - Y_DB - 2) / 24 for k in range(25)]
    sweep = [area_on(air, V(0, y, 0), V(0, 1, 0), up) for y in ys]
    us = [U_F + 2 + k * (U_IN - 0.6 - U_F - 2) / 12 for k in range(13)]
    sweep += [area_on(air, axis_pt(u), E, in_drop) for u in us]
    a_min = min(list(named.values()) + sweep)
    rep.check(f"air: narrowest {a_min / 100:.1f} cm2 (>= {AREA_MIN / 100:.0f} cm2)", a_min >= AREA_MIN,
              ", ".join(f"{k} {v / 100:.1f}" for k, v in named.items()))
    rep.check("air: the grate is not the bottleneck", named["grate"] >= a_min - 1.0,
              f"grate {named['grate'] / 100:.1f} cm2")

    # Print: lying on the slot's left end. Nothing past 45 degrees, and no layer starting in mid-air.
    pv = to_print(vent)
    m = export(rep, "vent", pv, "window-vent")
    area, worst = overhang(m)
    rep.check("print: no overhang past 45 degrees from vertical (1 degree tolerance)", area < 5.0,
              f"{area:.2f} mm2 past it; the flattest downward face is {worst:.1f} degrees from horizontal")
    lows = local_minima(m)
    rep.check("print: nothing starts in mid-air (no downward ridge or point off the bed)", not lows,
              f"{len(lows)} point(s)" + (": " + ", ".join(f"({p.x:.1f}, {p.y:.1f}, {p.z:.1f})" for p in lows[:6])
                                         if lows else ""))
    # The cuff's square end leans 45 degrees with its rim on the bed: its outer rim rises from the bed too flat to
    # hold itself (only a tube standing upright prints its end clean), so the slicer supports it from the bed. At
    # the top of the bore the end's rim closes over the bore as a short bridge. Nothing else may hang.
    tip, bridge, other = 0.0, 0.0, []
    for ln, mid in ridges(m):
        inst = V(mid.z - SLOT_W / 2, mid.y, -mid.x)            # back to the installed frame
        at_end = abs((inst.x + inst.z) / S2 - U_F) < 1.0
        if at_end and mid.z < 35:
            tip += ln
        elif at_end:
            bridge += ln
        else:
            other.append((ln, inst))
    rep.check("print: no downward ridge hangs, except the cuff's rim at the bed (slicer support) and its bore's top "
              "(a bridge)", sum(ln for ln, _ in other) < 1.0,
              f"cuff rim {tip:.0f} mm, bore top {bridge:.0f} mm; elsewhere {sum(ln for ln, _ in other):.1f} mm"
              + "".join(f" ({p.x:.0f}, {p.y:.0f}, {p.z:.0f})" for _, p in other[:4]))
    pb = pv.BoundBox
    rep.check("print: fits the X2D (256 x 256 x 261)", pb.XLength < 256 and pb.YLength < 256 and pb.ZLength < 261,
              f"{pb.XLength:.1f} x {pb.YLength:.1f} x {pb.ZLength:.1f}")
    bed = sum(f.Area for f in m.Facets if max(p[2] for p in f.Points) < 0.05)
    com = pv.Solids[0].CenterOfMass
    foot = pv.common(box(-big, big, -big, big, -1, 1.0))
    fc = foot.Solids[0].CenterOfMass if foot.Solids else V()
    rep.check("print: stands on the slot's end, the cuff's rim touching the bed", bed > 1000,
              f"{bed:.0f} mm2 on the bed; centre of mass {math.hypot(com.x - fc.x, com.y - fc.y):.0f} mm "
              f"sideways from the footprint's centre")

    cut = cyl(R_B + 5, U_F - 1, U_F + COUPON_L)
    coupon = vent.common(cut)
    coupon.rotate(V(0, 0, 0), V(0, 1, 0), -45)
    coupon.translate(V(0, 0, -coupon.BoundBox.ZMin))
    export(rep, "cuff coupon", coupon, "coupon-cuff", step=False)

    rep.part("window-vent", x=round(bb.XLength, 2), y=round(bb.YLength, 2), z=round(bb.ZLength, 2),
             into_room=round(-(Y_C - R_B), 1), below_slot_top=round(SLOT_H - z_low, 1),
             volume_cm3=round(vent.Volume / 1000, 1), areas_cm2={k: round(v / 100, 1) for k, v in named.items()},
             narrowest_cm2=round(a_min / 100, 1), grate_slats=len(cs), grate_gap=round(gap, 2),
             tube_mm=round(tube_l, 1), print_height=round(pb.ZLength, 1))
    rep.part("coupon-cuff", height=round(coupon.BoundBox.ZLength, 2), volume_cm3=round(coupon.Volume / 1000, 1))
    rep.finish()


try:
    main()
except SystemExit:
    raise
except Exception:
    traceback.print_exc()
    print("build failed with an exception")
    sys.stdout.flush()
    sys.exit(1)
