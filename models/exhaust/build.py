# Window vent for 100 mm (4-inch) flexible duct, with the duct running down the wall. A slim slot lies on the sill of
# a double-hung window, under the lower sash, which closes down onto it. Room-side of the sash the passage crosses the
# stool strip, then a hopper in front of the strip's edge turns the air down into a tube leaning 45 degrees to the
# left, which ends in the cuff the duct slides over. The tube's axis passes through the middle of the slot, so the
# duct's pull neither levers the vent off the sill nor twists it. A crosshatch grate across the mouth keeps animals
# out. Run: freecadcmd build.py (from this folder). Checks go to out/report.json; any failure exits 1.
#
# Frame (installed, the stool strip level): x across the window, centred, positive to the right as seen from the
# room; y outward, 0 at the closed sash's room-side face (negative is into the room); z up from the sill at the
# sash's room-side face. The sill under the sash slopes down outward at SILL_SLOPE.
# The passage is a closed duct from the cuff to the mouth: it carries a printer's fumes under a fan's pressure, so
# nothing of it is open to the room, and no part of the window is one of its walls. Its floor runs level over the
# stool strip, 0.5 mm clear of it, steps down at 45 degrees off the strip's edge, and runs level again under the sash
# to the mouth, where the ribs and end walls carry on below it as feet cut to the sill's slope. Room-side, a chute
# runs down at 45 degrees from the floor to the hopper's back.
# The files are written roof-down, as they print: the roof is one plane, on the bed, and installed down becomes up.
# So every face that faces up when installed faces down as it prints, and a level one is a ceiling laid over air.
# Two floors coupons had level floors bridging 23.5 mm from rib to rib in PETG, and both strung along every channel.
# Now nothing level is wider than FLAT_MAX (STANDARDS.md): between every two ribs stands a fin, and every rib, fin and
# end wall has a 45-degree haunch under the floor, which leaves it level for FLOOR_FLAT between two haunches. All
# else (the step, the chute, the hopper to its point, the tube, the grate's bars) slopes at 45 degrees or steeper.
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
# Degrees, the sill under the sash, down outward, measured against the stool strip's top (2026-12-13). The floors
# coupon, seated on its 3-degree floor on the sill, read 10 degrees on its roof (a phone's level), so the sill is 13
# from level; the strip falls 1 toward the room. The vent sits on both, so 14 between them. The 3 the first versions
# assumed, from photos, let the slot rock on the sill: the sash pressed it down and the part over the strip lifted.
SILL_SLOPE = env("SILL_SLOPE", 14.0)
SILL_BAND = (12.0, 16.0)              # the build seats it on sills this far either side of the measurement
TILT_MAX = 2.0                        # and on each the roof tilts no more than this, degrees,
SEAT_GAP_MAX = 1.5                    # leaving no gap over this under the sash or over the strip, mm

# --- The vent ---
SLOT_H = env("SLOT_H", 31.75)         # 1 1/4 in: the roof's height at the sash's face, how far the sash stays open
SLOT_W = env("SLOT_W", 220.0)         # the narrowest whose passage over the strip keeps AREA_MIN with margin
REACH = env("REACH", 12.0)            # the mouth stops this far past the sash's outside face
TURN_MIN = 40.0                       # room left before the storm frame for the air to turn up and out
LAYER_H = 0.24                        # slice.sh's layers
SKIN = env("SKIN", 0.72)              # the roof and the floors, which print flat: 3 layers
WALL = env("WALL", 0.84)              # walls that stand up as it prints: 2 lines
FUN_T = env("FUN_T", 0.84)            # the hopper's sloping walls, square to their faces
HEEL_CLEAR = 0.5                      # the underside over the stool strip clears it, so the slot sits flat under the sash
OAK_GAP = env("OAK_GAP", 5.0)         # below the strip's top, nothing comes nearer its front edge than this
B_LEN = 20.0                          # the hopper's rectangular outlet becomes the round tube over this length
DROP_HALF_Y = 35.0                    # the outlet's half-depth
TUBE_L = 30.0                         # straight tube from the transition to the cuff's end (>= CLAMP_L + BEAD_L)
R_MOUTH, R_FRONT = 6.0, 20.0          # plan corners: at the mouth, and room-side
R_HOP = 16.0                          # the hopper's edges, rounded (inside, less its wall), but for:
# Its point (the keel), outside. Inside, the two sloping walls close there as it prints, and whatever is not a point
# there is a ceiling the slicer closes with wall loops laid along the keel over air: at 8 mm outside (7.2 inside, 9.9 mm
# across where flatter than 45 degrees) loops of 54 to 105 mm at a stretch; with a level strip 4.4 mm wide in place of
# the round, four loops of 49 to 58 mm. So inside the walls run on at 45 degrees until they meet, with no round and no
# flat, and the outside is rounded only as far as leaves 0.7 mm of wall over that edge.
R_KEEL = env("R_KEEL", 1.2)
KEEL_HIP = env("KEEL_HIP", 14.0)      # inside, the keel ends this far from the front wall, in a 45-degree hip
R_FL = 16.0                           # its front edge on the outlet's side: the transition starts this far inside
                                      # the hopper, so its root covers the round (else the passage shows through)
CHAMFER = 0.6                         # edges on the bed, against elephant's foot

# --- The cuff: sized from the duct's nominal bore, the same sizes as the printed adapter at the printer ---
DUCT_ID = env("DUCT_ID", 100.0)       # 100 mm / 4-inch flexible duct, nominal bore
COLLAR_OD = DUCT_ID - 3.0             # slides into the duct with room for a hose clamp to close it
BEAD_OD = DUCT_ID + 1.0               # 1 mm over the bore, so the duct stretches over it and grips
COLLAR_WALL = env("COLLAR_WALL", 1.6)  # under a hose clamp
COLLAR_ID = COLLAR_OD - 2 * COLLAR_WALL
CLAMP_L = 26.0                        # at least this much straight tube behind the bead's front, for the clamp
BEAD_L = 3.0                          # the bead at the very end, square in front
BEAD_TAPER = 10.0                     # its back tapers to the collar over this length: printed roof-down, the cuff's
                                      # end is the top of a tube leaning 45 degrees, and a square back would start
                                      # in mid-air on the tube's underside; tapered, it is a 2 mm overhang at ~55 deg

# --- Inside ---
RIB_T = env("RIB_T", 0.84)            # ribs and fins: walls along y under the roof, which carry the sash; 2 lines
N_RIBS = int(env("N_RIBS", 9))        # ribs: they carry on under the floor as feet, and into the hopper
FLAT_MAX = 8.0                        # STANDARDS.md: nothing flat wider than this prints over air
FLOOR_FLAT = 5.9                      # the floors' flats: the widest ceiling the standard has printed
# The floor over the strip. Its first layer is bridges across the flats, so 3 layers leave two solid ones between the
# fumes and the room. With 2 (FLOOR_T=0.48) the passage over the strip is 40.7 cm2, not 40.2.
FLOOR_T = env("FLOOR_T", SKIN)
FIN_BACK = 6.0                        # the fins start this far room-side of the floor, under the chute
STIFF_D = 6.0                         # stiffeners inside the hopper's front and back faces and along its sloping
ROOF_D = 5.0                          # faces, this deep; under its roof, the ribs carry on this deep
GAP_MAX = 5.0                         # a house mouse passes about 6 mm
GAP = GAP_MAX - 0.4                   # the grate's square openings, across
BAR_W = 1.26                          # the grate's bars, across each layer (3 lines); they lean 45 degrees either way
BAR_T = BAR_W / S2                    # so square to their faces they are this thick
GRATE_L = 5.0                         # the bars' depth at the mouth
AREA_MIN = 4000.0                     # mm2: the narrowest passage may not be smaller than this (README)
VOL_MAX = 190.0                       # cm3: our filament budget. 153 until the floor was closed on fins and haunches
SLICED = 1.106                        # g of PETG sliced for each cm3 of the solid (167.2 g from 151.2 cm3)
COUPON_L = 20.0                       # the coupon: the bead and the clamp's band, enough to try the duct on
COUPON_RIBS = 2                       # the slot coupon: the slot's left end to this rib: four channels of both floors,
                                      # the step, the chute, the feet and the grate

# --- Derived ---
XR = SLOT_W / 2
TS = math.tan(math.radians(SILL_SLOPE))
HEEL_Z = STOOL_STEP + HEEL_CLEAR      # the underside over the strip
MOUTH_Y = SASH_T + REACH
R_O, R_B, R_I = COLLAR_OD / 2, BEAD_OD / 2, COLLAR_ID / 2
Y_GAP = -(OAK_D + OAK_GAP)
Y_C = Y_GAP - R_B                     # the tube's axis, in y: the bead's back on Y_GAP
Y_DB, Y_DF = Y_C + DROP_HALF_Y, Y_C - DROP_HALF_Y  # the hopper's back and front faces
E = V(1, 0, 1).normalize()            # up along the tube, away from the duct
F = V(1, 0, -1).normalize()           # across the tube, in the wall's plane
C_AX = -SLOT_H / 2                    # the tube's axis, x - z = C_AX: through the slot's middle (x 0, mid-height)
# The outlet, in the tube's frame (w across it, along F): its left edge on the tube's left side, so the tube's
# underside as it prints (installed up-left) runs straight on from the hopper's face; its right edge inside the
# circle at the outlet's corners, so the bore's top as it prints only widens on its way to the circle.
W_L = -R_O
W_R = math.sqrt(R_I ** 2 - (DROP_HALF_Y - FUN_T) ** 2) - 0.4 + FUN_T
# Its right end, which as it prints is the lip where the bore's top leaves the hopper's sloping face, comes to a point
# on the bore's bottom line, its flanks TD_PHI off the slot's depth. Square across, that lip would start as a 64 mm
# ridge in mid-air; a flank in the 45-degree face climbs at asin(sin(TD_PHI) / sqrt 2) instead, from the outlet's
# sides to the point, so each layer reaches LAYER_H / tan(that) further along it.
TD_PHI = math.radians(55.0)
TD_RC = 6.0                            # the flanks' corners into the sides
LIP_MIN = 33.0                         # the least climb the lip may have, degrees from level (0.37 mm a layer)
# The hopper: its left face is the outlet's plane, x + z = H_C, square to the tube, reaching the roof at the slot's
# left end; its right face, x - z = C_R2, reaches the slot's right end at the floor's height inside. Both 45 degrees,
# so the hopper's mouth spans the slot and every channel between the ribs empties into it.
H_C = -XR + SLOT_H
C_R2 = XR - WALL - HEEL_Z - SKIN + FUN_T * S2
APEX = ((H_C + C_R2) / 2, (H_C - C_R2) / 2)
U_OUT = H_C / S2                      # positions along the tube's axis (E), from the origin's projection
APEX_W = (APEX[0] - APEX[1] - C_AX) / S2   # the point, across the tube (w)
U_C = U_OUT - B_LEN                   # where the tube is round
U_F = U_C - TUBE_L                    # the cuff's free end
Y_RAMP = HEEL_Z / (1 - TS)            # the underside steps off the strip at 45 degrees and meets the sill here,
Z_FLOOR = -Y_RAMP * TS                # at this height, and follows the sill from there to the mouth
Y_H0 = Y_GAP                          # the floor starts OAK_GAP in front of the strip's edge; room-side, the chute
Y_HK = Y_H0 - (FUN_T * S2 - FLOOR_T)  # inside, the chute leaves the floor's level here
Y_SA = FUN_T * S2 - FLOOR_T           # inside, the step leaves the floor over the strip here
Y_SB = HEEL_Z + FUN_T * S2 - Z_FLOOR - SKIN   # and meets the floor under the sash here
ZL_A, ZL_B = HEEL_Z + FLOOR_T, Z_FLOOR + SKIN   # the two floors' tops, inside: over the strip, under the sash
Z_CHUTE = HEEL_Z - (Y_H0 - Y_DB)      # the chute's foot outside, on the hopper's back face
X_V = -XR + 9.0                       # the hopper's short upright wall, where its left face would meet the roof
# The plan steps in to it behind the hopper in an S of two arcs this radius. At 20 the S ran on over the strip and
# narrowed the slot over it, which is the passage's narrowest part; at 10 it ends 1 mm short of the floor.
R_S = 10.0
S_TURN = math.acos(1 - (X_V + XR) / (2 * R_S))   # each arc's turn
S_D = R_S * math.tan(S_TURN / 2)                 # its tangent length


def _walls():
    """The ribs, a fin between every two of them and between each end wall and the first, all with the same channel
    between them; and the haunch each wall gets under the floor, the size that leaves FLOOR_FLAT level in a channel."""
    n = 2 * N_RIBS + 1
    ch = (SLOT_W - 2 * WALL - n * RIB_T) / (n + 1)
    xs = [-XR + WALL + ch * (k + 1) + RIB_T * (k + 0.5) for k in range(n)]
    return xs[1::2], xs[0::2], max(0.0, (ch - FLOOR_FLAT) / 2), ch


RIB_X, FIN_X, HAUNCH, CHANNEL = _walls()


def chute_in(y):
    """The chute's inside height at y: the 45-degree line down, room-ward, from where it leaves the floor's level."""
    return ZL_A - (Y_HK - y)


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
        sys.stdout.flush()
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


def loft(w0, w1):
    return Part.makeLoft([w0, w1], True, True)


def xz_prism(pts, y0, y1):
    return Part.Face(poly([V(x, y0, z) for x, z in pts])).extrude(V(0, y1 - y0, 0))


def yz_prism(pts, x0, x1):
    return Part.Face(poly([V(x0, y, z) for y, z in pts])).extrude(V(x1 - x0, 0, 0))


def fuse_all(shapes):
    s = shapes[0].multiFuse(shapes[1:]) if len(shapes) > 1 else shapes[0]
    return s.removeSplitter()


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(r, u0, u1):
    return Part.makeCylinder(r, u1 - u0, axis_pt(u0), E)


def outline_wire(inset, z):
    """The vent's plan, one closed curve at height z, moved in by inset: the room-side corners, the mouth's, and an S
    behind the hopper's left end where the slot's end steps in to the hopper's upright wall. Counter-clockwise."""
    y4 = Y_DB + S_D
    y3 = y4 + (X_V + XR) / math.tan(S_TURN)
    corners = [((XR, Y_DF), R_FRONT, 1), ((XR, MOUTH_Y), R_MOUTH, 1), ((-XR, MOUTH_Y), R_MOUTH, 1),
               ((-XR, y3), R_S, 1), ((X_V, y4), R_S, -1), ((X_V, Y_DF), R_FRONT, 1)]
    n = len(corners)
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = corners[i][0], corners[(i + 1) % n][0]
        ln = math.hypot(x1 - x0, y1 - y0)
        dx, dy = (x1 - x0) / ln, (y1 - y0) / ln
        lines.append(((x0 - dy * inset, y0 + dx * inset), (dx, dy)))   # left of travel is inside
    pts = [meet(*lines[i - 1], *lines[i]) for i in range(n)]
    def tangent(i):
        (ax, ay), (bx, by) = lines[i - 1][1], lines[i][1]
        r = corners[i][1] - inset * corners[i][2]
        return r, r * math.tan(math.acos(max(-1.0, min(1.0, ax * bx + ay * by))) / 2)

    edges = []
    for i in range(n):
        (px, py), conv = pts[i], corners[i][2]
        r, d = tangent(i)
        (ax, ay), (bx, by) = lines[i - 1][1], lines[i][1]
        t1, t2 = (px - ax * d, py - ay * d), (px + bx * d, py + by * d)
        cx, cy = t1[0] - ay * r * conv, t1[1] + ax * r * conv
        mx, my = px - cx, py - cy
        k = r / math.hypot(mx, my)
        edges.append(Part.Arc(V(*t1, z), V(cx + mx * k, cy + my * k, z), V(*t2, z)).toShape())
        q = pts[(i + 1) % n]
        bq = (q[0] - bx * tangent((i + 1) % n)[1], q[1] - by * tangent((i + 1) % n)[1])
        if math.hypot(bq[0] - t2[0], bq[1] - t2[1]) > 1e-6:
            edges.append(Part.LineSegment(V(*t2, z), V(*bq, z)).toShape())
    return Part.Wire(edges)


def outline(inset=0.0, z0=-400.0, z1=400.0):
    return Part.Face(outline_wire(inset, z0)).extrude(V(0, 0, z1 - z0))


def rr_wire(u, wc, a, b, r):
    """A rounded rectangle square to the tube at u, centred at w = wc, y = Y_C (half-sizes a across, b in y): 8
    edges, counter-clockwise in (w, y), starting at the bottom of its right side."""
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


def outlet_td(inset):
    """The outlet's pointed section moved in by inset: its top end and its point (w), its half-depth (0.5 inside the
    hopper's faces), its top corners' radius and its flanks' corners' radius. Inside (inset FUN_T) the point sits 0.4
    inside the bore's line, so the bore's top as it prints runs straight on from it to the round tube."""
    half = math.pi / 2 - TD_PHI          # between a flank and the tube's axis, at the point
    wp = R_I - 0.4 + (FUN_T - inset) / math.sin(half)
    return W_L + inset, wp, DROP_HALF_Y - inset - 0.5, 3.0 - inset, TD_RC - inset


def td_wire(u, wl, wp, b, r, rc):
    """The outlet's section square to the tube at u: 9 edges, counter-clockwise in (w, y) from the point, and their
    lengths, to loft edge for edge with td_circle()."""
    sp, cp = math.sin(TD_PHI), math.cos(TD_PHI)
    tau = math.pi / 2 - TD_PHI           # each flank's turn into its side
    dt = rc * math.tan(tau / 2)
    fw = wp - b * math.tan(TD_PHI)       # where a flank would meet its side

    def p(w, y):
        return axis_pt(u, w, Y_C + y)

    def arc(c, rad, a0, a1):
        return Part.Arc(*[p(c[0] + rad * math.cos(a), c[1] + rad * math.sin(a))
                          for a in (a0, (a0 + a1) / 2, a1)]).toShape()

    def line(p0, p1):
        return Part.LineSegment(p(*p0), p(*p1)).toShape()

    f1, f0 = (fw + sp * dt, b - cp * dt), (fw + sp * dt, -b + cp * dt)
    c1, c0 = (f1[0] - rc * cp, f1[1] - rc * sp), (f0[0] - rc * cp, f0[1] + rc * sp)
    edges = [line((wp, 0), f1), arc(c1, rc, TD_PHI, math.pi / 2), line((fw - dt, b), (wl + r, b)),
             arc((wl + r, b - r), r, math.pi / 2, math.pi), line((wl, b - r), (wl, -(b - r))),
             arc((wl + r, -(b - r)), r, math.pi, 1.5 * math.pi), line((wl + r, -b), (fw - dt, -b)),
             arc(c0, rc, -math.pi / 2, -TD_PHI), line(f0, (wp, 0))]
    flank, side = math.hypot(wp - f1[0], f1[1]), fw - dt - wl - r
    lens = [flank, rc * tau, side, r * math.pi / 2, 2 * (b - r), r * math.pi / 2, side, rc * tau, flank]
    return Part.Wire(edges), lens


def td_circle(u, rad, lens):
    """The tube's circle at u in arcs in the proportions of lens, the first starting on +w (the bore's top as it
    prints), so a ruled loft maps the outlet's point to it and each edge to its share of the circle."""
    tot, ang = sum(lens), [0.0]
    for ln in lens:
        ang.append(ang[-1] + 2 * math.pi * ln / tot)

    def p(t):
        return axis_pt(u, rad * math.cos(t), Y_C + rad * math.sin(t))

    return Part.Wire([Part.Arc(p(ang[k]), p((ang[k] + ang[k + 1]) / 2), p(ang[k + 1])).toShape()
                      for k in range(len(lens))])


def td_trans(inset, rad):
    """The transition: the outlet's section straight through the hopper's wall from inside the hopper (its front edge's
    round leaves the outlet's plane, so a start on the plane would leave a groove at the root), then ruled to the
    round tube from the wall's outer face. Inside and out both turn at that face, so the wall keeps its thickness,
    and the inside's lip is the pointed section itself."""
    g = outlet_td(inset)
    w0, lens = td_wire(U_OUT + R_FL, *g)
    w1, _ = td_wire(U_OUT, *g)
    return Part.makeLoft([w0, w1, td_circle(U_C, rad, lens)], True, True)


def outlet(inset):
    """The hopper's outlet rectangle (w from W_L to W_R, y within DROP_HALF_Y), and its corner radius: the stiffening
    band keeps clear of it."""
    w0, w1 = W_L + inset, W_R - inset
    return (w0 + w1) / 2, (w1 - w0) / 2, DROP_HALF_Y - inset, 3.0 - inset


def meet(p0, d0, p1, d1):
    """Where the lines p0 + s d0 and p1 + t d1 cross, in (x, z)."""
    den = d0[0] * d1[1] - d0[1] * d1[0]
    s = ((p1[0] - p0[0]) * d1[1] - (p1[1] - p0[1]) * d1[0]) / den
    return (p0[0] + s * d0[0], p0[1] + s * d0[1])


def inset_poly(pts, ds):
    """A clockwise polygon in (x, z) with edge i moved ds[i] inward (its corners where the moved edges cross)."""
    n = len(pts)
    lines = []
    for i in range(n):
        (x0, z0), (x1, z1) = pts[i], pts[(i + 1) % n]
        ln = math.hypot(x1 - x0, z1 - z0)
        nx, nz = (z1 - z0) / ln, -(x1 - x0) / ln          # to the right of travel: inside, for clockwise
        lines.append(((x0 + nx * ds[i], z0 + nz * ds[i]), (x1 - x0, z1 - z0)))
    return [meet(*lines[i - 1], *lines[i]) for i in range(n)]


def hopper_section(inside):
    """The hopper in (x, z), clockwise from the roof's left end: the roof, the slot's right end down to the right face,
    the apex, the left face (the outlet's plane), and a short upright wall where the left face would meet the roof in
    a knife edge (no fillet survives one); the wall stands where the plan's room-side corner rounding ends."""
    x_v = X_V if inside else X_V - 3   # outside, the plan's edge cuts the wall: one face with the slot's S above it
    pts = [(x_v, SLOT_H), (XR, SLOT_H), (XR, XR - C_R2), APEX, (x_v, H_C - x_v)]
    return inset_poly(pts, [SKIN, WALL, FUN_T, FUN_T, WALL]) if inside else pts


def slot_profile(inside):
    """The slot in (y, z), from the hopper's back face to the mouth. Outside: the roof, the mouth, and the underside:
    level under the sash's floor (the feet stand below it), the 45-degree step up onto the strip, level over the
    strip, and the chute down to the hopper's back face. Inside: the same line, moved in by the floors' skins and by
    FUN_T square to the step and the chute, so the passage is closed underneath all the way."""
    if not inside:
        return [(Y_DB, SLOT_H), (MOUTH_Y, SLOT_H), (MOUTH_Y, Z_FLOOR), (Y_RAMP, Z_FLOOR), (0.0, HEEL_Z),
                (Y_H0, HEEL_Z), (Y_DB, Z_CHUTE)]
    top, y0, y_m = SLOT_H - SKIN, Y_DB + WALL, MOUTH_Y + 1
    return [(y0, top), (y_m, top), (y_m, ZL_B), (Y_SB, ZL_B), (Y_SA, ZL_A), (Y_HK, ZL_A), (y0, chute_in(y0))]


def normal_at(face, p):
    u, v = face.Surface.parameter(p)
    return face.normalAt(u, v)


def fillet_mixed(shape, kind, tries):
    """Fillet the edges kind(edge, faces) names (None: leave it), each at its kind's radius, all in one operation;
    tries is a list of {kind: radius} taken in order until one gives a valid solid no bigger than before. Returns the
    shape and the radii used ({} if none did)."""
    picks = []
    for i, e in enumerate(shape.Edges):
        fs = shape.ancestorsOfType(e, Part.Face)
        if len(fs) != 2:
            continue
        m = e.valueAt((e.FirstParameter + e.LastParameter) / 2)
        if normal_at(fs[0], m).dot(normal_at(fs[1], m)) > 0.995:
            continue
        k = kind(e, fs)
        if k:
            picks.append((i, k))
    bb = shape.BoundBox
    for radii in tries:
        doc = App.newDocument("fillet")
        try:
            b = doc.addObject("Part::Feature", "b")
            b.Shape = shape
            f = doc.addObject("Part::Fillet", "f")
            f.Base = b
            f.Edges = [(i + 1, radii[k], radii[k]) for i, k in picks]
            doc.recompute()
            t = f.Shape.copy()
        finally:
            App.closeDocument(doc.Name)
        if t.isNull() or not t.isValid() or len(t.Solids) != 1 or t.Volume >= shape.Volume:
            continue
        tb = t.BoundBox
        if all(abs(a - c) < 0.01 or (a > c if k < 3 else a < c) for k, (a, c) in enumerate(
                zip((tb.XMin, tb.YMin, tb.ZMin, tb.XMax, tb.YMax, tb.ZMax),
                    (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)))):
            return t, radii
    return shape, {}


def hopper_kind(inside):
    """The hopper's edges below its roof and off its back face, outside or in: its point (the keel), its front edge
    on the outlet's side, and the rest."""
    d = FUN_T * S2 if inside else 0.0
    top, back, front = (SLOT_H - SKIN, Y_DB - FUN_T, Y_DF + WALL) if inside else (SLOT_H, Y_DB, Y_DF)

    def kind(e, fs):
        bb = e.BoundBox
        if bb.ZMin > top - 0.5 or bb.YMin > back - 0.01:
            return None
        m = e.valueAt((e.FirstParameter + e.LastParameter) / 2)
        if abs(m.x - APEX[0]) < 1 and abs(m.z - APEX[1] - d) < 1:
            return "keel"
        if bb.YMax < front + 0.01 and abs(m.x + m.z - H_C - d) < 0.5:
            return "front-left"
        return "edge"
    return kind


def outer_envelope():
    rounded = {}
    slot = yz_prism(slot_profile(False), -XR, XR).common(outline())
    hop = xz_prism(hopper_section(False), Y_DF, Y_DB).common(outline())
    tries = [{"edge": e, "keel": R_KEEL, "front-left": R_FL} for e in (R_HOP, 14.0, 12.0)]
    hop, used = fillet_mixed(hop, hopper_kind(False), tries)
    rounded["hopper"] = int(bool(used))
    rounded["hopper radius"] = used.get("edge", 0)
    # Its sides start 0.5 inside the front and back faces and cross them as they flare (a start on the face itself
    # left the cuff a separate solid).
    trans = td_trans(0, R_O)
    tube = cyl(R_O, U_F + BEAD_L, U_C)
    bead = cyl(R_B, U_F, U_F + BEAD_L).fuse(Part.makeCone(R_B, R_O, BEAD_TAPER, axis_pt(U_F + BEAD_L), E))
    outer = slot
    for t in (hop, trans, tube, bead):
        outer = outer.fuse(t)
    outer = outer.removeSplitter()
    # The bed's edges: cut by the plan's outline drawn in CHAMFER at the roof (a chamfer round the whole roof at once
    # fails where the hopper meets it).
    c = CHAMFER
    lo = box(-400, 400, -400, 400, -400, SLOT_H - c)   # everything below the bevel (the cuff reaches past the plan)
    top = loft(outline_wire(0, SLOT_H - c), outline_wire(c, SLOT_H))
    capped = outer.common(lo.fuse(top))
    rounded["roof chamfer"] = int(capped.isValid() and len(capped.Solids) == 1)
    outer = capped if rounded["roof chamfer"] else outer
    return outer, trans, rounded, used


def passage(used):
    """The air's space, and the slot's part of it alone (the ribs and the grate stay inside that). The pieces overlap
    solidly where they join: a sliver of overlap between near-tangent faces once left a skin across the bore."""
    rounded = {}
    inner_plan = outline(WALL)
    mouth = box(-XR + R_MOUTH, XR - R_MOUTH, MOUTH_Y - WALL - 1, MOUTH_Y + 2, -400, 400)
    slot = yz_prism(slot_profile(True), -XR + WALL, XR - WALL).common(inner_plan.fuse(mouth))
    sec = hopper_section(True)
    # The hopper's inside: built as the outside is, from the section moved in by its walls, and rounded by the
    # outside's radii less the wall, so every round keeps the wall's thickness (an offset of the outside fails).
    # But its point, which stays sharp: a round there is a ceiling (R_KEEL).
    hop = xz_prism(sec, Y_DF, Y_DB - FUN_T).common(outline(WALL))
    kind = hopper_kind(True)

    def but_keel(e, fs):
        k = kind(e, fs)
        return None if k == "keel" else k

    radii = {k: r - FUN_T for k, r in used.items() if k != "keel"}
    hop, got = fillet_mixed(hop, but_keel, [radii] if used else [])
    rounded["hopper inside"] = int(bool(got))
    # The keel's front end: there the front edges' two rounds run into each other in a bowl, flatter than 45 degrees.
    # So the keel ends KEEL_HIP short of the front wall, and from its end the inside climbs to those rounds as a cone
    # at 45 degrees, its point on the keel's line.
    y_h = Y_DF + WALL + KEEL_HIP
    hip = Part.makeCone(0, 300, 300, V(APEX[0], y_h, APEX[1] + FUN_T * S2), V(0, 0, 1))
    hipped = hop.common(hip.fuse(box(-400, 400, y_h, 400, -400, 400)))
    rounded["keel hip"] = int(hipped.isValid() and len(hipped.Solids) == 1 and hipped.Volume < hop.Volume)
    hop = hipped
    # Through the back wall: the hopper's inside as it is just in front of the wall (its rounds included), carried
    # into the slot, above the chute's inside, which runs on through the wall at its 45 degrees: so the wall below
    # the opening starts, as it prints, where the chute reaches it.
    cut = hop.common(box(-400, 400, Y_DB - FUN_T - 0.6, Y_DB - FUN_T - 0.5, Z_CHUTE - 3, 400))
    face = [f for f in cut.Faces if abs(f.normalAt(0, 0).y) > 0.99 and f.CenterOfMass.y > Y_DB - FUN_T - 0.55][0]
    ya, yb = Y_DB - FUN_T - 2, Y_DB + WALL + 2
    above = yz_prism([(ya, 400), (yb, 400), (yb, chute_in(yb)), (ya, chute_in(ya))], -400, 400)
    join = face.extrude(V(0, FUN_T + WALL + 1.0, 0)).common(above)
    trans = td_trans(FUN_T, R_I)   # as outside
    bore = cyl(R_I, U_F - 1, U_C)
    s = slot
    for t in (hop, join, trans, bore):   # one at a time: a single multi-fuse here left the tube apart
        s = s.fuse(t)
    return s.removeSplitter(), slot, hop.fuse(join), join, trans, rounded


def stiffeners():
    """Inside the hopper: on its front and back faces at each rib's x, under its roof carrying each rib on, and along
    its sloping faces at mid-depth (away from the outlet). Shallow, so they stiffen the panels without walling off
    the air, and every one stands up or leans 45 degrees as it prints."""
    st = []
    for x in RIB_X:
        x0, x1 = x - RIB_T / 2, x + RIB_T / 2
        st.append(box(x0, x1, Y_DF, Y_DF + WALL + STIFF_D, -200, 100))
        zt = chute_in(Y_DB - WALL)   # its end slopes 45 degrees off the wall, in line with the chute's inside
        st.append(yz_prism([(Y_DB - WALL - STIFF_D, -200), (Y_DB, -200), (Y_DB, zt), (Y_DB - WALL, zt),
                            (Y_DB - WALL - STIFF_D, zt - STIFF_D)], x0, x1))
        st.append(box(x0, x1, Y_DF, Y_DB + WALL + 0.5, SLOT_H - SKIN - ROOF_D, 100))
    sec = hopper_section(True)
    deep = inset_poly(hopper_section(False), [SKIN, WALL, FUN_T + STIFF_D, FUN_T + STIFF_D, WALL + 3])
    y0, y1 = Y_C - RIB_T / 2, Y_C + RIB_T / 2
    band = xz_prism(sec, y0, y1).cut(xz_prism(deep, y0 - 1, y1 + 1))
    wc, a, b, r = outlet(0)
    # Not on the left face from the outlet to the point either: a fin square to a 45-degree wall always has its
    # lower end in mid-air as it prints, unless that end meets a wall (the band's other ends do).
    w0, w1 = W_L - 3, APEX_W + 10
    keep_out = Part.Face(rr_wire(U_OUT - 2, (w0 + w1) / 2, (w1 - w0) / 2, b + 3, r + 3)).extrude(
        E * (FUN_T + STIFF_D + 6))
    st.append(band.cut(keep_out))
    return st


def slot_walls():
    """Inside the slot, every wall that runs along y, each standing on the roof as it prints: the ribs, from the
    hopper's back wall to the mouth, and the fins, from FIN_BACK room-side of the floor, under the chute.
    And under the floor a haunch on each side of every rib and fin and on both end walls: a 45-degree corbel HAUNCH
    deep, which leaves the floor level for FLOOR_FLAT between two of them. It follows the floor: level over the
    strip, down the step (where the floor needs none, but each floor's edge there is laid across the channel), and
    level under the sash to the mouth."""
    w = [box(x - RIB_T / 2, x + RIB_T / 2, Y_DB - FUN_T - 1, MOUTH_Y, -100, 100) for x in RIB_X]
    w += [box(x - RIB_T / 2, x + RIB_T / 2, Y_H0 - FIN_BACK, MOUTH_Y, -100, 100) for x in FIN_X]
    faces = [(-XR + WALL, 1), (XR - WALL, -1)] + [(x + sg * RIB_T / 2, sg) for x in RIB_X + FIN_X for sg in (-1, 1)]
    h, e = HAUNCH, 0.3   # each reaches e into its wall and into the floor's skin
    drop = Y_SB - Y_SA
    for xf, sg in faces:
        def tri(y, zl, xf=xf, sg=sg):
            return Part.Face(poly([V(xf - sg * e, y, zl - e), V(xf + sg * (h + e), y, zl - e),
                                   V(xf - sg * e, y, zl + h + e)]))
        w += [tri(Y_HK, ZL_A).extrude(V(0, Y_SA - Y_HK, 0)), tri(Y_SA, ZL_A).extrude(V(0, drop, -drop)),
              tri(Y_SB, ZL_B).extrude(V(0, MOUTH_Y - Y_SB, 0))]
    return w


def feet():
    """Under the sash's level floor, from the step's foot to the mouth: each rib and both end walls carried down to
    the sill, so the slot stands on the sill's slope across its width. As it prints they are walls standing on the
    floor. Not along the mouth: the pockets between them stay open outward. Each reaches up into the floor's skin."""
    top = Z_FLOOR + 0.3
    prof = [(Y_RAMP, top), (MOUTH_Y, top), (MOUTH_Y, -MOUTH_Y * TS), (Y_RAMP, -Y_RAMP * TS)]
    ring = outline().cut(outline(WALL))
    walls = [ring.common(box(XR - R_MOUTH, 400, -400, 400, -400, 400)),
             ring.common(box(-400, -XR + R_MOUTH, -400, 400, -400, 400))]
    ribs = [box(x - RIB_T / 2, x + RIB_T / 2, -400, 400, -400, 400) for x in RIB_X]
    return yz_prism(prof, -XR - 1, XR + 1).common(fuse_all(ribs + walls)).common(outline())


def sill(deg):
    """The sill under the sash, sloping down outward."""
    t = box(-1000, 1000, 0, 1000, -1000, 0)
    t.rotate(V(0, 0, 0), V(1, 0, 0), -deg)
    return t


def slab45(c, sgn, t, y0, y1):
    """A slab t thick between the planes x - sgn*z = c -+ t*sqrt(2)/2, from y0 to y1: a grate bar leaning 45 degrees
    (sgn 1 rises to the right, -1 to the left). It grows from the bar or wall below it as it prints."""
    h = t * S2 / 2
    if sgn > 0:
        pts = [(c - h - 60, -60), (c + h - 60, -60), (c + h + 100, 100), (c - h + 100, 100)]
    else:
        pts = [(c - h + 60, -60), (c + h + 60, -60), (c + h - 100, 100), (c - h - 100, 100)]
    return xz_prism(pts, y0, y1)


def grate_bars():
    """Two families of bars at +-45 degrees, GAP apart square to their faces: square openings standing on a corner."""
    pitch = (GAP + BAR_T) * S2         # along x - z (or x + z) from one bar to the next
    y0, y1 = MOUTH_Y - GRATE_L, MOUTH_Y
    bars = []
    for sgn in (1, -1):
        k0 = int(math.floor((-XR - SLOT_H - 10) / pitch))
        k1 = int(math.ceil((XR + SLOT_H + 10) / pitch))
        bars += [slab45(k * pitch, sgn, BAR_T, y0, y1) for k in range(k0, k1 + 1)]
    return bars


def build():
    outer, otrans, r_out, used = outer_envelope()
    inner, slot_in, hop_in, join, itrans, r_in = passage(used)
    shell = outer.cut(inner)
    # The slot's walls and the grate's bars, kept to the cut (so the bars end at the mouth's inside edge, and
    # everything at the floor).
    fins = fuse_all(slot_walls() + grate_bars()).common(slot_in.fuse(join))
    fins = fins.fuse(fuse_all(stiffeners()).common(hop_in))
    vent = shell.fuse(fins).fuse(feet()).removeSplitter()
    air = inner.cut(fins).common(box(-XR - 30, XR + 1, -400, MOUTH_Y, -400, 200))
    return vent, outer, inner, air, otrans, itrans, {**r_out, **r_in}


def to_print(s):
    """Roof-down: turn it over about x (installed z becomes -z, y becomes -y), the roof on the bed."""
    t = s.copy()
    t.rotate(V(0, 0, 0), V(1, 0, 0), 180)
    t.translate(V(0, 0, -t.BoundBox.ZMin))
    return t


def export(rep, label, s, name, step=True):
    stl = os.path.join(OUT, name + ".stl")
    m = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.08, Relative=False)
    m.write(stl)
    rep.check(f"{label}: STL one watertight body", Mesh.Mesh(stl).isSolid() and m.countComponents() == 1)
    if step:
        s.exportStep(os.path.join(OUT, name + ".step"))
    return m


def footprint(m):
    """A mesh's extent on the bed, in its own frame: x from, to, y from, to. slice_check.py finds the slicer's first
    layer on it before it trusts anything else it reads back."""
    pts = [p for f in m.Facets if max(q[2] for q in f.Points) < 0.05 for p in f.Points]
    return [round(v, 2) for v in (min(p[0] for p in pts), max(p[0] for p in pts),
                                  min(p[1] for p in pts), max(p[1] for p in pts))]


def from_print(p, zmax):
    """A point of the printed part back in the installed frame: to_print turned it over about x and lifted it."""
    return V(p.x, -p.y, zmax - p.z)


def is_lip(q):
    """An installed point on the outlet's lip, round its pointed end: where the bore's top leaves the hopper's face."""
    u, w = (q.x + q.z) / S2, ((q.x - q.z) - C_AX) / S2
    wl, wp, b, r, rc = outlet_td(FUN_T)
    return (U_OUT - 0.5 < u < U_OUT + R_FL + 0.5 and wp - b * math.tan(TD_PHI) - rc - 2 < w < wp + 1
            and abs(q.y - Y_C) < b + 1.5)


def air_span(shape, c, slabs, reach=60.0):
    """How far a level ceiling spans over air at c, a point on it (print frame): the layer under it is cut from the
    shape, and the nearest plastic on that layer found either way along x, which is the way slice.sh lays every bridge
    (bridge_angle 180). A ceiling short along y but long along x is not let through: the slicer would bridge it the
    long way. A side with no plastic within reach counts as reach, so a ledge held on one side only reads as wider
    than anything allowed. slabs keeps the cut layers, by height."""
    key = round(c.z, 2)
    if key not in slabs:
        bb = shape.BoundBox
        slabs[key] = shape.common(Part.makeBox(bb.XLength + 2, bb.YLength + 2, LAYER_H / 2,
                                               V(bb.XMin - 1, bb.YMin - 1, c.z - 0.75 * LAYER_H)))
    p = V(c.x, c.y, c.z - LAYER_H / 2)

    def far(dx):
        hit = Part.makeLine(p, p + V(dx, 0, 0) * reach).common(slabs[key])
        return min((v.Point.distanceToPoint(p) for v in hit.Vertexes), default=reach)

    return far(1) + far(-1)


def flat_place(q):
    """Which of the two places built to have level ceilings an installed point is in, if either: the floors."""
    if Y_HK - 1 < q.y < Y_SA + 1.5 and abs(q.z - ZL_A) < 0.1:
        return "over the strip"
    if Y_SB - 1.5 < q.y < MOUTH_Y + 0.1 and abs(q.z - ZL_B) < 0.1:
        return "under the sash"
    return "elsewhere"


def in_bead(q):
    """An installed point on the bead's tapered back: on the tube's underside as it prints, a ledge of
    (BEAD_OD - COLLAR_OD) / 2 at 45 degrees less the taper's angle."""
    u = (q.x + q.z) / S2
    return U_F + BEAD_L - 0.5 < u < U_F + BEAD_L + BEAD_TAPER + 0.5 and math.hypot(
        ((q.x - q.z) - C_AX) / S2, q.y - Y_C) > R_O - 0.5


BEAD_TILT = 45 - math.degrees(math.atan((R_B - R_O) / BEAD_TAPER))


def exact_tilt(shape, faces, c):
    """The tilt from straight down of the shape's own surface at c (a facet's centre): the mesh's facets along an edge
    can be slivers, and 0.02 mm of deflection across a 0.25 mm sliver tips it 4.5 degrees. None if c is on no face."""
    pv = Part.Vertex(c)
    best = None
    for bb, f in faces:
        if bb.isInside(c):
            d = f.distToShape(pv)[0]
            if d < 0.1 and (best is None or d < best[0]):
                best = (d, f)
    if best is None:
        return None
    f = best[1]
    n = f.normalAt(*f.Surface.parameter(c))
    return math.degrees(math.acos(max(-1.0, min(1.0, -n.z))))


def overhang(m, zmax, shape, limit_deg=45.0, tol_deg=1.0, level_deg=5.0):
    """Faces off the bed that face down flatter than limit_deg - tol_deg as it prints, each facet judged by the
    shape's own surface where it has one. No place is let off. Level ones are ceilings: they are returned, to be
    measured. Returns (ceilings as (area, centre, points), the other area, its flattest tilt, where, the bead's
    taper, the area the surface cleared)."""
    flattest, other, where, bead, cleared, flats = 90.0, 0.0, None, 0.0, 0.0, []
    faces = []
    for f in shape.Faces:
        bb = f.BoundBox
        bb.enlarge(0.1)
        faces.append((bb, f))
    for f in m.Facets:
        n = f.Normal
        if n.z >= 0 or min(p[2] for p in f.Points) < 0.05:
            continue
        tilt = math.degrees(math.acos(min(1.0, -n.z)))
        if tilt >= limit_deg - tol_deg:
            continue
        c = V(*[sum(p[k] for p in f.Points) / 3 for k in range(3)])
        q = from_print(c, zmax)
        if in_bead(q) and tilt > BEAD_TILT - 1.5:
            bead += f.Area
            continue
        t = exact_tilt(shape, faces, c)
        if t is not None and t >= limit_deg - tol_deg:
            cleared += f.Area
            continue
        tilt = tilt if t is None else t
        if tilt < level_deg:
            flats.append((f.Area, c, [V(*p) for p in f.Points]))
            continue
        other += f.Area
        if tilt < flattest:
            flattest, where = tilt, q
    return flats, other, flattest, where, bead, cleared


def on_edge(p, flats, tol=0.03):
    """Whether p lies on an edge of one of the level facets: a ridge there is a ceiling's own edge."""
    for _a, _c, pts in flats:
        for k in range(3):
            a, b = pts[k], pts[(k + 1) % 3]
            ab = b - a
            t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.dot(ab), 1e-12)))
            if (a + ab * t).distanceToPoint(p) < tol:
                return True
    return False


def local_minima(m, bed=0.05, eps=1e-3):
    """Mesh vertices off the bed with no lower neighbour, among faces that look down and none that looks up: where a
    layer would start in mid-air."""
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
    straight down between them, along an edge flatter than 45 degrees. Returns (length, midpoint, climb) per edge."""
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
                continue
            if np.dot(n1, n2) > math.cos(math.radians(turn_deg)):
                continue
            arc = n1 * (1 - ts) + n2 * ts
            if (arc[:, 2] / np.linalg.norm(arc, axis=1)).min() >= lim:
                continue
            d = P[v] - P[u]
            ln = float(np.linalg.norm(d))
            if abs(d[2]) / ln < math.sin(math.radians(limit_deg - tol_deg)):
                out.append((ln, V(*((P[u] + P[v]) / 2)), math.degrees(math.asin(min(1.0, abs(d[2]) / ln)))))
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
    vent, outer, inner, air, otrans, itrans, rounded = build()
    big = 1000

    air_bits = [a for a in air.Solids if a.Volume > 1.0]
    rep.check("vent: valid, one solid; its passage one solid, open end to end", vent.isValid()
              and len(vent.Solids) == 1 and len(inner.Solids) == 1 and len(air_bits) == 1,
              f"{len(vent.Solids)} solid(s), passage {len(inner.Solids)}, air {len(air_bits)}")
    rep.check("edges: every rounding and chamfer applied",
              all(v for k, v in rounded.items() if "radius" not in k),
              ", ".join(f"{k} {v}" for k, v in rounded.items()))
    bb = vent.BoundBox
    z_low = bb.ZMin
    rep.check(f"vent: {bb.XLength:.0f} wide, {bb.YLength:.0f} deep, {bb.ZLength:.0f} tall; the cuff's end "
              f"{-z_low:.0f} mm below the sill", abs(bb.ZMax - SLOT_H) < 0.01 and abs(bb.YMax - MOUTH_Y) < 0.01,
              f"{bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f}")
    # Sealed, twice over. The cut leaves the body only at the mouth and the cuff's end. And the finished solid, its
    # mouth and the cuff's end capped, shuts the passage in: cut from a box round it, the passage is a piece of its
    # own, the size of the air. A hole anywhere, or a wall that failed to join, would let it run into the outside:
    # a 2 mm hole through the floor, the step or the chute leaves one space, not two.
    ends = box(-400, 400, MOUTH_Y - 0.01, 400, -400, 400).fuse(cyl(300, U_F - 50, U_F + 0.01))
    leak = inner.cut(outer).cut(ends)
    leak_v = leak.Volume
    where = "" if leak_v < 1e-3 else " at ({:.0f}, {:.0f}, {:.0f})".format(*leak.BoundBox.Center)
    caps = box(-XR, XR, MOUTH_Y - 0.2, MOUTH_Y + 1, Z_FLOOR, SLOT_H).fuse(cyl(R_O, U_F - 1, U_F + 0.2))
    around = box(bb.XMin - 5, bb.XMax + 5, bb.YMin - 5, bb.YMax + 5, bb.ZMin - 5, bb.ZMax + 5)
    voids = sorted((v.Volume for v in around.cut(vent.fuse(caps)).Solids if v.Volume > 1.0), reverse=True)
    air_v = sum(a.Volume for a in air_bits)
    shut = len(voids) == 2 and abs(voids[1] - air_v) < 0.01 * air_v
    rep.check("passage: a closed duct, open only at the mouth and the cuff's end; with both capped, the solid "
              "shuts it in", leak_v < 1e-3 and shut,
              f"{leak_v:.4f} mm3 of the cut outside the body{where}; capped, {len(voids)} spaces: the outside, and "
              + (f"the passage, {voids[1] / 1000:.0f} cm3 (the air is {air_v / 1000:.0f})" if len(voids) > 1
                 else "none shut in"))
    past = itrans.common(cyl(300, U_C - 1, U_OUT)).cut(otrans).Volume
    rep.check("transition: the inside lies within the outside", past < 1.0, f"{past:.3f} mm3 outside")
    vol = vent.Volume / 1000
    rep.check(f"weight: {vol:.1f} cm3 (<= {VOL_MAX:.0f}), about {vol * SLICED:.0f} g sliced", vol <= VOL_MAX)

    # The window. The frame has the stool strip level; the sill under the sash slopes down outward at SILL_SLOPE.
    stand = {
        f"sash (closed onto the roof at {SLOT_H:.2f}, up to {SASH_SLOP:.0f} mm room-side)":
            box(-big, big, -SASH_SLOP, SASH_T, SLOT_H, big),
        f"stool strip ({STOOL_STEP:.1f} above the sill, {OAK_D:.0f} deep, solid below), with {OAK_GAP:.0f} mm "
        f"to spare in front": box(-big, big, -OAK_D - OAK_GAP, 0, -big, STOOL_STEP),
        f"sill under the sash, sloping {SILL_SLOPE:.0f} degrees": sill(SILL_SLOPE),
        f"storm window frame (y >= {SILL_DEPTH:.0f})": box(-big, big, SILL_DEPTH, big, -big, big),
    }
    for label, s in stand.items():
        v = vent.common(s).Volume
        rep.check(f"window: clears the {label}", v < 1e-6, f"{v:.4f} mm3")
    # Off the measured slope, the sash comes down level onto the roof and presses the vent onto the sill and the strip
    # until it can go no lower: the pose that leaves the sash lowest, found from the vent's own underside. On a
    # shallower sill the feet's tips at the mouth land first and it tips up outward onto the strip's front edge; on a
    # steeper one the floor lands flat on the strip and the feet stand clear, and the sash may rock it outward about
    # the strip's sash-side corner until they touch.
    low = [(q.y, q.z) for q in vent.tessellate(0.1)[0] if q.z < HEEL_Z + 1 and q.y > -OAK_D - 1]
    low.append((-OAK_D, HEEL_Z))   # the floor over the strip's front edge: a flat face has no vertex there

    def posed(th, t):
        c, sn = math.cos(th), math.sin(th)
        pts = [(y * c - z * sn, y * sn + z * c) for y, z in low]
        return pts, max((STOOL_STEP if y < 0 else -y * t) - z for y, z in pts)

    def sash_z(th, t):
        return posed(th, t)[1] + max(y * math.sin(th) + SLOT_H * math.cos(th) for y in (-SASH_SLOP, SASH_T))

    def seat(deg):
        t = math.tan(math.radians(deg))
        a, b = -math.radians(4), math.radians(4)
        for _ in range(60):   # golden section: the sash's height is convex in the tilt
            m1, m2 = b - (b - a) / 1.618034, a + (b - a) / 1.618034
            a, b = (a, m2) if sash_z(m1, t) < sash_z(m2, t) else (m1, b)
        th = (a + b) / 2
        pts, h = posed(th, t)
        roof = [y * math.sin(th) + SLOT_H * math.cos(th) + h for y in (-SASH_SLOP, SASH_T)]
        strip = min(z + h - STOOL_STEP for y, z in pts if -OAK_D <= y <= 0)
        feet = min(z + h + y * t for y, z in pts if y > 0)
        # the outward rock about the strip's sash-side corner, until something under the sash meets the sill
        rock = min([(z + h + y * t) / y for y, z in pts if y > 1] + [math.radians(TILT_MAX)]) if feet > 1e-3 else 0.0
        return th, h, max(roof) - min(roof), strip, feet, rock

    for deg in SILL_BAND:
        th, h, gap, strip, feet, rock = seat(deg)
        tv = vent.copy()
        tv.rotate(V(0, 0, 0), V(1, 0, 0), math.degrees(th))
        tv.translate(V(0, 0, h))
        # the strip, and 1 mm in front of its face below its top: tipped up outward, the hopper swings toward it
        v_oak = tv.common(box(-big, big, -OAK_D, 0, -big, STOOL_STEP).fuse(
            box(-big, big, -OAK_D - 1, -OAK_D, -big, STOOL_STEP - 1))).Volume
        v_sill = tv.common(sill(deg)).Volume
        lift = strip + OAK_D * math.sin(rock)
        tilt = abs(math.degrees(th)) + math.degrees(rock)
        rep.check(f"window: on a {deg:.0f}-degree sill the sash seats it with its roof tilted "
                  f"{round(math.degrees(th), 1) + 0.0:+.1f} degrees (outward up), {gap:.1f} mm under the sash at its low end, "
                  f"{strip:.1f} above the strip at its front edge and the feet's tips {feet:.1f} above the sill; "
                  f"rocked outward onto its feet, {lift:.1f} above the strip (<= {TILT_MAX:.0f} degrees, "
                  f"<= {SEAT_GAP_MAX:.1f} mm), and 1 mm clear of the strip's face",
                  v_oak < 1e-3 and v_sill < 1e-3 and tilt <= TILT_MAX and max(gap, lift) <= SEAT_GAP_MAX,
                  f"strip {v_oak:.4f} mm3, sill {v_sill:.4f} mm3, raised {h:.2f}")
    rep.check(f"window: {SILL_DEPTH - MOUTH_Y:.0f} mm from the mouth to the storm frame for the air to turn "
              f"(>= {TURN_MIN:.0f})", SILL_DEPTH - MOUTH_Y >= TURN_MIN)

    # The duct's pull: along the bore's axis, measured from the built bore.
    bc = max(air.common(slab(axis_pt((U_F + U_C) / 2), E)).Solids, key=lambda t: t.Volume).CenterOfMass
    arm = abs((bc.x - bc.z) - (0 - SLOT_H / 2)) / S2
    rep.check("duct: the bore's axis passes through the slot's middle, so the duct's pull doesn't twist the vent",
              arm < 1.0, f"{arm:.2f} mm from the slot's centre")

    # The cuff.
    tube_l = U_C - U_F
    probe = cyl(R_I - 0.05, U_F, U_C)
    sleeve = cyl(R_B + 2, U_F + BEAD_L + BEAD_TAPER + 0.05, U_C - 0.05).cut(cyl(R_O + 0.05, U_F, U_C))
    ring = cyl(R_B, U_F + 0.05, U_F + BEAD_L - 0.05).cut(cyl(R_B - 0.05, U_F, U_F + BEAD_L))
    outside = cyl(R_B + 5, U_F - 1, U_C - 0.05).cut(cyl(R_B + 0.05, U_F - 2, U_C))
    v_probe, v_sleeve, v_out = (vent.common(s).Volume for s in (probe, sleeve, outside))
    band = tube_l - BEAD_L - BEAD_TAPER
    rep.check(f"cuff: bore {COLLAR_ID:.1f} clear, collar {COLLAR_OD:.0f} behind a {BEAD_OD:.0f} bead, "
              f"{tube_l:.0f} mm of tube (>= {CLAMP_L:.0f}), {band:.0f} mm straight for the clamp's band",
              v_probe < 1e-6 and v_sleeve < 1e-6 and v_out < 1e-6 and vent.common(ring).Volume > 0.95 * ring.Volume
              and tube_l >= CLAMP_L and band >= 14.0,
              f"bore {v_probe:.4f} mm3, behind the bead {v_sleeve:.4f} mm3, past the bead {v_out:.4f} mm3")

    # The grate: no opening holds a GAP_MAX circle (each opening shrunk by GAP_MAX / 2 vanishes).
    yg = MOUTH_Y - GRATE_L / 2
    sec = air.common(slab(V(0, yg, 0), V(0, 1, 0), 0.02))
    faces = [f for f in sec.Faces if abs(f.normalAt(0, 0).y) > 0.99 and f.CenterOfMass.y < yg]
    fits = 0
    for f in faces:
        try:
            if f.makeOffset2D(-GAP_MAX / 2).Area > 1e-3:
                fits += 1
        except Exception:
            pass  # the offset ate the whole opening
    rep.check(f"grate: bars at +-45 degrees, {GAP:.1f} mm openings; none holds a {GAP_MAX:.0f} mm circle",
              fits == 0 and len(faces) > 50, f"{len(faces)} openings, {fits} too big")
    # The floors: every rib and fin stands on the roof under them, and reaches them.
    posts = [vent.common(box(x - 0.2, x + 0.2, y0, y1, z0, z0 + 0.2)).Volume / (0.4 * 0.2 * (y1 - y0))
             for x in RIB_X + FIN_X for y0, y1, zl in ((Y_H0 + 1, -1.0, ZL_A), (Y_SB + 1, MOUTH_Y - GRATE_L - 1, ZL_B))
             for z0 in (SLOT_H - SKIN - 0.3, zl + HAUNCH + 0.1)]
    rep.check(f"floors: {len(RIB_X)} ribs and {len(FIN_X)} fins carry them from the roof, a haunch of {HAUNCH:.1f} "
              f"on each and on the end walls, so no floor is level for more than {FLOOR_FLAT:.1f} mm (<= "
              f"{FLAT_MAX:.0f}, STANDARDS.md)",
              min(posts) > 0.99 and CHANNEL - 2 * HAUNCH <= FLOOR_FLAT + 1e-6 and FLOOR_FLAT <= FLAT_MAX,
              f"channels of {CHANNEL:.1f} between walls; the walls {min(posts) * 100:.0f} % solid under both floors")

    # Air: each leg's free area across its own direction, ribs, stiffeners and bars taken out.
    back = box(-big, big, -big, Y_DB, -big, big)                  # the hopper and the tube, not the slot
    in_slot = box(-big, big, Y_DB, big, Z_CHUTE - 2, big)         # the slot and the chute, not the tube
    named = {
        "the slot under the sash": area_on(air, V(0, SASH_T / 2, 0), V(0, 1, 0)),
        "the throat over the strip's edge": area_on(air, V(0, -2.0, 0), V(0, 1, 0)),
        "over the strip": min(area_on(air, V(0, y, 0), V(0, 1, 0), in_slot) for y in (Y_H0 + 0.5, -OAK_D / 2, -6.0)),
        "into the hopper": area_on(air, V(0, Y_DB - WALL / 2, 0), V(0, 1, 0),
                                   box(-big, big, -big, big, Z_CHUTE - 2, big)),
        "the hopper's mouth": area_on(air, V(0, 0, HEEL_Z), V(0, 0, 1), box(-big, big, Y_DF, Y_DB, -big, big)),
        "the outlet": area_on(air, axis_pt(U_OUT - 0.5), E, back),
        "the outlet, in the hopper's wall": area_on(air, axis_pt(U_OUT + FUN_T / 2), E,
                                                    Part.Face(td_wire(U_OUT + 5, *outlet_td(-2))[0]).extrude(-E * 10)),
        "the round tube": area_on(air, axis_pt((U_C + U_F) / 2), E),
        "the grate": area_on(air, V(0, yg, 0), V(0, 1, 0)),
    }
    ys = [Y_DB + 2 + k * (MOUTH_Y - 1 - Y_DB - 2) / 24 for k in range(25)]
    sweep = [area_on(air, V(0, y, 0), V(0, 1, 0), in_slot if y < 0 else None) for y in ys]
    us = [U_F + 2 + k * (U_OUT - 0.5 - U_F - 2) / 12 for k in range(13)]
    sweep += [area_on(air, axis_pt(u), E, back) for u in us]
    a_min = min(list(named.values()) + sweep)
    rep.check(f"air: narrowest {a_min / 100:.1f} cm2 (>= {AREA_MIN / 100:.0f} cm2)", a_min >= AREA_MIN,
              ", ".join(f"{k} {v / 100:.1f}" for k, v in named.items()))
    rep.check("air: the grate is not the bottleneck", named["the grate"] >= a_min - 1.0,
              f"grate {named['the grate'] / 100:.1f} cm2")

    # Print: roof-down. Nothing past 45 degrees but measured ceilings and the bead's taper; nothing in mid-air.
    zmax = bb.ZMax
    pv = to_print(vent)
    m = export(rep, "vent", pv, "window-vent")
    flats, other, flat, where, bead, cleared = overhang(m, zmax, pv)
    # Each level ceiling, measured on the layer under it, by the place it is in.
    slabs, wide = {}, {"over the strip": [0.0, 0.0], "under the sash": [0.0, 0.0], "elsewhere": [0.0, 0.0]}
    for area, c, _pts in flats:
        w = wide[flat_place(from_print(c, zmax))]
        w[0] += area
        w[1] = max(w[1], air_span(pv, c, slabs))
    # Over the layer under it a flat reads wider than it is built: the haunches are a layer narrower there.
    limits = {"over the strip": FLOOR_FLAT + 2 * LAYER_H, "under the sash": FLOOR_FLAT + 2 * LAYER_H,
              "elsewhere": 1.0}
    rep.check(f"print: no overhang past 45 degrees from vertical (1 degree tolerance), and no place let off; level "
              f"ceilings only under the two floors ({FLOOR_FLAT:.1f} mm), each measured along x over the layer under "
              f"it, none over {FLAT_MAX:.0f} mm (STANDARDS.md)",
              other < 5.0 and all(w[1] <= min(limits[k], FLAT_MAX) for k, w in wide.items())
              and wide["over the strip"][0] > 0 and wide["under the sash"][0] > 0,
              "; ".join(f"{k}: {w[0]:.0f} mm2 level, {w[1]:.1f} mm at most over air" for k, w in wide.items())
              + f"; the bead's taper {bead:.0f} mm2 at {BEAD_TILT:.0f} deg from level, a {R_B - R_O:.0f} mm ledge; "
              f"{cleared:.1f} mm2 of the mesh's facets cleared by the surface itself; sloping past 45 degrees "
              f"{other:.2f} mm2, flattest {flat:.1f} degrees"
              + (f" at ({where.x:.0f}, {where.y:.0f}, {where.z:.0f})" if where else ""))
    lows = local_minima(m)
    rep.check("print: nothing starts in mid-air (no downward ridge or point off the bed)", not lows,
              f"{len(lows)} point(s)" + (": " + ", ".join(
                  "({:.0f}, {:.0f}, {:.0f})".format(*from_print(p, zmax)) for p in lows[:6]) if lows else ""))
    rs = [(ln, mid, from_print(mid, zmax), sl) for ln, mid, sl in ridges(m)]
    lip = [(ln, sl) for ln, _mid, q, sl in rs if is_lip(q)]
    edge = [ln for ln, mid, q, _sl in rs if not is_lip(q) and on_edge(mid, flats)]
    rs = [(ln, q) for ln, mid, q, _sl in rs if not (is_lip(q) or on_edge(mid, flats))]
    flat_lip = sum(ln for ln, sl in lip if sl < LIP_MIN)
    rep.check(f"print: the outlet's lip climbs at {LIP_MIN:.0f} degrees or more from level as it prints (each layer "
              f"{LAYER_H / math.tan(math.radians(LIP_MIN)):.2f} mm further at most), from the outlet's sides to its point",
              flat_lip < 1.0, f"lip {sum(ln for ln, _ in lip):.1f} mm, its least climb "
              f"{min((sl for ln, sl in lip if ln > 0.5), default=90.0):.1f} degrees; {flat_lip:.1f} mm flatter")
    rep.check(f"print: no downward ridge hangs, but a measured ceiling's own edge, {FLAT_MAX:.0f} mm at most",
              sum(ln for ln, _ in rs) < 1.0 and max(edge, default=0.0) <= FLAT_MAX,
              f"{sum(ln for ln, _ in rs):.1f} mm" + "".join(f" ({q.x:.0f}, {q.y:.0f}, {q.z:.0f})" for _, q in rs[:4])
              + f"; {len(edge)} ceiling edges, the longest {max(edge, default=0.0):.1f} mm")
    pb = pv.BoundBox
    rep.check("print: fits the X2D (256 x 256 x 261)", pb.XLength < 256 and pb.YLength < 256 and pb.ZLength < 261,
              f"{pb.XLength:.1f} x {pb.YLength:.1f} x {pb.ZLength:.1f}")
    on_bed = [f for f in m.Facets if max(p[2] for p in f.Points) < 0.05]
    bed = sum(f.Area for f in on_bed)
    rep.check("print: stands on its roof", bed > 20000, f"{bed / 100:.0f} cm2 on the bed")
    # For slice_check.py, which reads the slicer's G-code back: each part's footprint on the bed (the STL's frame),
    # and for the vent the places build.py lets a face be flatter than 45 degrees, where the slicer may want a
    # support (installed frame).
    slicer = {"zmax": round(zmax, 3), "footprint": footprint(m),
              "supports": {
                  "the floor's flats over the strip": {"box": [[-XR, XR], [Y_HK - 1, Y_SA + 1.5],
                                                               [HEEL_Z - 1, ZL_A + HAUNCH + 1]]},
                  "the floor's flats under the sash": {"box": [[-XR, XR], [Y_SB - 1.5, MOUTH_Y + 1],
                                                               [Z_FLOOR - 1, ZL_B + HAUNCH + 1]]},
                  "the bead's taper": {"c_ax": C_AX, "y_c": Y_C, "u": [U_F + BEAD_L, U_F + BEAD_L + BEAD_TAPER],
                                       "r": [R_O, R_B]}}}

    cut = cyl(R_B + 5, U_F - 1, U_F + COUPON_L)
    coupon = vent.common(cut)
    coupon.rotate(V(0, 0, 0), V(0, 1, 0), -45)
    coupon.translate(V(0, 0, -coupon.BoundBox.ZMin))
    m_cuff = export(rep, "cuff coupon", coupon, "coupon-cuff", step=False)
    # The slot coupon, cut from the vent itself and printed the same way up: the slot's left end to rib COUPON_RIBS,
    # from the hopper's back face to the mouth. To print before the whole vent and to stand in the window: four
    # channels of both floors on their haunches and fins, the step, the chute, the feet and the grate.
    xc = RIB_X[COUPON_RIBS - 1] + RIB_T / 2
    # From the chute's own low edge: a millimetre lower took a 0.2 mm flake of the hopper's round with it.
    cut = box(-XR - 1, xc, Y_DB, 0, Z_CHUTE, SLOT_H + 1).fuse(
        box(-XR - 1, xc, 0, MOUTH_Y + 1, -MOUTH_Y * TS - 1, SLOT_H + 1))
    slot_c = to_print(vent.common(cut))
    m_slot = export(rep, "slot coupon", slot_c, "coupon-slot", step=False)
    fc = m_slot.BoundBox   # the mesh's: the cut solid's own box is loose, and read 60.7 x 119.0 x 83.4
    rep.check(f"slot coupon: one solid, the slot's left end to rib {COUPON_RIBS}, on its roof",
              len(slot_c.Solids) == 1 and slot_c.isValid(),
              f"{fc.XLength:.1f} x {fc.YLength:.1f} x {fc.ZLength:.1f}, {slot_c.Volume / 1000:.1f} cm3")
    vent.exportStep(os.path.join(OUT, "window-vent-installed.step"))

    rep.part("window-vent", x=round(bb.XLength, 2), y=round(bb.YLength, 2), z=round(bb.ZLength, 2),
             into_room=round(-bb.YMin, 1), below_sill=round(-z_low, 1), volume_cm3=round(vol, 1),
             areas_cm2={k: round(v / 100, 1) for k, v in named.items()}, narrowest_cm2=round(a_min / 100, 1),
             ribs=len(RIB_X), fins=len(FIN_X), floor_flat_mm=round(CHANNEL - 2 * HAUNCH, 1),
             grate_gap=GAP, tube_mm=round(tube_l, 1),
             print_height=round(pb.ZLength, 1), sill_slope_deg=SILL_SLOPE, lift_at_max_slope=round(lift, 1),
             slicer=slicer)
    rep.part("coupon-cuff", height=round(coupon.BoundBox.ZLength, 2), volume_cm3=round(coupon.Volume / 1000, 1),
             slicer={"footprint": footprint(m_cuff)})
    rep.part("coupon-slot", x=round(fc.XLength, 1), y=round(fc.YLength, 1), z=round(fc.ZLength, 1),
             volume_cm3=round(slot_c.Volume / 1000, 1), slicer={"footprint": footprint(m_slot)})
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
