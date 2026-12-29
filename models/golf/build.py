# Golf tees that print lying down, in three lengths, with a mark sunk into the head. A tee printed standing has its
# layers across the shank and snaps where they meet; lying down, the layers run along it. So the tee has a flat back
# on the bed and a front that rises from the shank to a flat-faced head, where the mark sits. The ball's seat is a
# shallow dish in the head's end whose rim the ball rests on, all round. Run: freecadcmd build.py (from this folder).
# Checks go to out/report.json; any failure exits 1.
#
# Frame (as printed, and as in the files): x along the tee, 0 at its point and L at the head's end, which is up when
# it stands in the ground; y across its face; z up from the bed, out of its face. Looking down on the face with the
# head at the top, the mark reads the right way round.
#
# MARK names a JSON file of strokes (marks/flag.json, the default), or a set: a mark for each tee in turn and one for
# the case's lid (marks/good-luck.json). Any other mark is built into out/<its id>/, so its files never mix with the
# ones the website publishes.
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


def env(name, default):
    return float(os.environ.get(name, default))


# --- The rules and the ball ---
MAX_LEN = 101.6                       # the Rules of Golf: a tee is at most 4 in long (Rule 4.3/Equipment Rules 6)
BALL_D = 42.67                        # the smallest ball the rules allow (1.680 in): the one that sits lowest
LENGTHS = [float(s) for s in os.environ.get("LENGTHS", "54,70,83").split(",")]  # 2 1/8, 2 3/4, 3 1/4 in

# --- The tee (chosen; the coupon settles the head) ---
HEAD_W = env("HEAD_W", 14.0)          # across the face at the end: the seat's width
HEAD_BASE_W = env("HEAD_BASE_W", 12.4)  # where the neck meets the head: still room for the mark
HEAD_T = env("HEAD_T", 8.0)           # off the bed: the seat is HEAD_W x HEAD_T, the ball sits on it at +-4
HEAD_L = env("HEAD_L", 12.0)          # the head, flat-faced, flaring a little to its end: it carries the mark
NECK_L = env("NECK_L", 10.0)          # it flares from the shank to the head over this, smoothly at both ends
RIM_R = env("RIM_R", 2.5)             # the head's end corners, rounded as seen on its face
SHANK_W = env("SHANK_W", 5.6)         # under the head; a wooden tee is about 5 mm round
SHANK_T = env("SHANK_T", 5.0)
TAPER_W = env("TAPER_W", 4.6)         # the shank narrows to this where the point starts
TIP_L = env("TIP_L", 12.0)            # the point
TIP = 1.2                             # the point's end, across and off the bed: blunt enough to print, sharp enough
TOP_R = env("TOP_R", 1.5)             # the front's long edges are rounded
BOT_C = 0.4                           # the back's long edges are chamfered 45 degrees: no elephant's foot to trim

# --- The seat ---
SEAT_R = env("SEAT_R", 6.5)           # the dish meets the head's end in a circle this big (it runs off the face)
DISH_R = env("DISH_R", 16.0)          # the dish's sphere: smaller than the ball's, so the ball rests on its rim
SEAT_MARGIN = 3.5                     # the ball's contacts must surround the tee's axis by at least this

# --- The mark ---
MARK = os.environ.get("MARK", os.path.join(HERE, "marks", "flag.json"))
MARK_SIZE = env("MARK_SIZE", 8.0)     # its unit box, in mm
STROKE_W = env("STROKE_W", 0.5)       # each stroke's groove: more than a line (0.42) so the slicer keeps it open
MARK_DEPTH = env("MARK_DEPTH", 0.6)   # three 0.2 mm layers
MIN_LAND = 0.45                       # the plastic left between two strokes that don't touch: about a line
FACE_MARGIN = 0.8                     # the mark stays this far inside the head's flat face

# --- The depth notches: a small V across the shank's front, the mark's side, every NOTCH_STEP of tee showing above the
# ground, measured from the head's end, so a tee goes in to the same depth every time. Only the front: a groove all
# round would look like a line to snap it at (2026-12-28), and would take far more of the shank ---
NOTCH_STEP = env("NOTCH_STEP", 10.0)  # chosen: every 10 mm (2026-12-28); 0 for none
NOTCH_FIRST = env("NOTCH_FIRST", 30.0)  # the first: the shank starts HEAD_L + NECK_L (22 mm) down, under the neck
NOTCH_D = env("NOTCH_D", 0.4)         # how deep into the front: a 90-degree V, 0.8 mm wide, that fades out over the
#                                       rounded edges, about 4 mm long. The sides and the back are untouched
NOTCH_MARGIN = 1.0                    # each V's edges stay this far from where the point and the neck begin, on the
#                                       straight shank, where the front is flat and level
MIN_NOTCH_SECTION = 0.9               # at least this much of the shank's cross-section left at a notch (they leave
#                                       94 %): it marks the tee, it mustn't weaken it, as a notch sits at the ground
#                                       line, where a struck tee bends

# --- The coupon: the head of the middle length, with the mark at three sizes ---
COUPON_SIZES = [MARK_SIZE, MARK_SIZE + 0.5, MARK_SIZE + 1.0]  # smaller closes up a dense mark: its land check fails
COUPON_SHANK = 6.0                    # this much shank below the neck, to hold it by

# --- The case: CASE_EACH of each length in fitted pockets, heads at alternate ends so the row nests. The lid turns
# on two hinges at the back, each on a 5 mm steel dowel (printed hinge pins split along their layers). A ridge on
# the lid's front lip clicks into a groove in a sprung bar in the base's front. The bar flexes, not the lip: the
# bar prints standing and bends sideways, within its layers; the lip prints standing on the lid and would bend
# across them. The case coupon settles the fits and the click ---
CASE_EACH = int(env("CASE_EACH", 3))
CLEAR = env("CLEAR", 0.4)             # round each tee in its pocket, a side: it drops in and lifts out
RIB = env("RIB", 0.84)                # the least wall between two pockets: two lines
RIB_H = env("RIB_H", 4.0)             # the pockets' walls: under the shank's 5 mm, so a head stands 4 mm proud to pinch
CASE_WALL = env("CASE_WALL", 2.4)     # the ends and the back
CASE_FLOOR = env("CASE_FLOOR", 1.6)
HEAD_GAP = 0.5                        # between the heads' faces and the lid
LID_T = env("LID_T", 2.0)
CASE_R = 3.0                          # the front corners, seen from above
PIN_D, PIN_L = 5.0, 30.0              # the dowels: 5 x 30 mm stainless, two (the kit has 10 to 40 mm)
PIN_PRESS = env("PIN_PRESS", 5.2)     # the PCIe box's test print (PLA, 2026-12-01): 5.1 too tight, 5.2 presses in;
PIN_FREE = env("PIN_FREE", 5.4)       # 5.4 turns freely. Both on plain round holes lying down, as here: a 5 mm hole's
#                                       top bridges itself, and holes print small. ABS may differ: the coupon brackets it
COUPON_FITS = ((5.2, 5.4), (5.3, 5.5))  # the coupon's two hinges, (press, free): the left one dimple, the right two
KNUCKLE_R = 6.0                       # the barrel. The lid's knuckles print on a flat cut AXIS_DROP below its top, and
AXIS_DROP = 4.2                       # at most 0.707 r that leaves no face under them flatter than 45 degrees (0.70 r);
#                                       the flat leaves 1.5 mm over the free hole and 1.6 over the press hole
MIN_PIN_WALL = 1.2                    # the least plastic round a pin's hole, measured on the solids: three lines
KNUCKLE_GAP = 0.4                     # between the knuckles along the pin
HINGE_CLEAR = 0.5                     # round a knuckle, where the other part turns past it
LIP_T, LIP_H = 1.2, 3.2               # the lid's front lip: thickness, and how far it reaches down the base's front
LIP_CLEAR = 0.15                      # between the lip and the base's front
BAR_L = env("BAR_L", 50.0)            # the sprung bar's free length, in the middle of the front
BAR_T = env("BAR_T", 1.6)             # its thickness: four lines
BAR_SLOT = 1.0                        # the slot behind it, through the floor, that it bends into
INNER_WALL = 0.84                     # between that slot and the pockets: two lines
FRONT_WALL = LIP_T + LIP_CLEAR + BAR_T + BAR_SLOT + INNER_WALL
SNAP = env("SNAP", 0.3)               # how far the lip's ridge pushes the bar in, passing; 45-degree ramps both ways
E_ABS = 2000.0                        # MPa, printed ABS: a round number for the estimates, not a measurement
MU = 0.3                              # plastic on plastic, for the estimates
LID_MARK = env("LID_MARK", 30.0)      # the mark on the lid: its height, mm, unless a wide one needs less to fit
LID_STROKE = env("LID_STROKE", 1.4)
LID_EDGE = 6.0                        # the lid's mark stays this far inside its top's edges
COUPON_CASE = (56.0, 20.0)            # the case coupon's inside: both hinges and the whole bar, no pockets



def load_mark(ref, base):
    """A mark: its strokes in a box one unit high and `width` wide (u right, v up). A file's own strokes; a row of
    marks side by side, `gap` apart; or another mark, turned 180 degrees."""
    if isinstance(ref, str):
        path = os.path.join(base, ref)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        base = os.path.dirname(path)
    else:
        data = ref
    if "file" in data:
        m = load_mark(data["file"], base)
        if data.get("turn", 0) == 180:
            w = m["width"]
            m = dict(m, strokes=[[[w - u, 1 - v] for u, v in st] for st in m["strokes"]])
        return dict(m, id=data.get("id", m["id"]))
    if "row" in data:
        gap, x, strokes = data.get("gap", 0.15), 0.0, []
        for r in data["row"]:
            m = load_mark(r, base)
            strokes += [[[u + x, v] for u, v in st] for st in m["strokes"]]
            x += m["width"] + gap
        return {"id": data["id"], "strokes": strokes, "width": x - gap}
    return {"id": data["id"], "strokes": data["strokes"], "width": data.get("width", 1.0)}


with open(MARK, encoding="utf-8") as f:
    MARK_DATA = json.load(f)
MARK_ID = MARK_DATA["id"]
if "tees" in MARK_DATA:  # a set: the tees take its marks in turn; the lid has its own
    TEE_MARKS = [load_mark(r, os.path.dirname(MARK)) for r in MARK_DATA["tees"]]
    CASE_MARK = load_mark(MARK_DATA["case"], os.path.dirname(MARK)) if "case" in MARK_DATA else TEE_MARKS[0]
else:
    TEE_MARKS = [load_mark(os.path.basename(MARK), os.path.dirname(MARK))]
    CASE_MARK = TEE_MARKS[0]
DEFAULT_MARK = os.path.abspath(MARK) == os.path.join(HERE, "marks", "flag.json")
OUT = os.path.join(HERE, "out") if DEFAULT_MARK else os.path.join(HERE, "out", MARK_ID)


class Report:
    def __init__(self, name):
        os.makedirs(OUT, exist_ok=True)
        self.name = name
        self.data = {"build": name, "mark": MARK_ID, "checks": [], "parts": {}}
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
            json.dump(self.data, f, indent=2, ensure_ascii=False)
        failed = [c["check"] for c in self.data["checks"] if not c["ok"]]
        print(f"{self.name}: " + (f"{len(failed)} check(s) failed" if failed else "all checks pass"))
        sys.stdout.flush()
        return 1 if failed else 0


# --- The body: a ruled loft through cross-sections ---

def section(x, w, t):
    """The cross-section at x: flat back on the bed, 45-degree chamfers, straight sides, rounded front edges."""
    c = min(BOT_C, 0.2 * w, 0.3 * t)
    r = min(TOP_R, 0.4 * w, t - c - 0.15)
    hw = w / 2
    a = r * (1 - math.sqrt(0.5))
    p = [V(x, -(hw - c), 0), V(x, hw - c, 0), V(x, hw, c), V(x, hw, t - r), V(x, hw - a, t - a), V(x, hw - r, t),
         V(x, -(hw - r), t), V(x, -(hw - a), t - a), V(x, -hw, t - r), V(x, -hw, c)]
    return Part.Wire([Part.LineSegment(p[0], p[1]).toShape(), Part.LineSegment(p[1], p[2]).toShape(),
                      Part.LineSegment(p[2], p[3]).toShape(), Part.Arc(p[3], p[4], p[5]).toShape(),
                      Part.LineSegment(p[5], p[6]).toShape(), Part.Arc(p[6], p[7], p[8]).toShape(),
                      Part.LineSegment(p[8], p[9]).toShape(), Part.LineSegment(p[9], p[0]).toShape()])


def profile(L):
    """(x, width, thickness) stations from the point to the head's end. Straight tapers need only their ends (a
    ruled loft is exact between them); the point and the neck are curves, so they get a station every 0.5-1 mm."""
    x_neck = L - HEAD_L - NECK_L
    st = []
    n = 12
    for k in range(n + 1):           # the point: a bullet, full by its end
        s = k / n
        f = 1 - (1 - s) ** 2
        st.append((TIP_L * s, TIP + (TAPER_W - TIP) * f, TIP + (SHANK_T - TIP) * f))
    n = int(round(NECK_L / 0.5))
    for k in range(n + 1):           # the neck: smooth into the shank and into the head, across and off the bed
        s = k / n
        g = 3 * s * s - 2 * s ** 3
        st.append((x_neck + NECK_L * s, SHANK_W + (HEAD_BASE_W - SHANK_W) * g, SHANK_T + (HEAD_T - SHANK_T) * g))
    st.append((L, HEAD_W, HEAD_T))
    return st


def flat_half(L, x):
    """Half the width of the front's flat at x: the face's half-width less its rounded edge."""
    st = profile(L)
    for (x0, w0, _), (x1, w1, _) in zip(st, st[1:]):
        if x0 <= x <= x1:
            w = w0 + (w1 - w0) * (x - x0) / (x1 - x0)
            return w / 2 - min(TOP_R, 0.4 * w)
    return 0.0


def seat_centre(L):
    """The dish's sphere: it meets the head's end (x = L) in a circle of SEAT_R round the head's axis."""
    return V(L + math.sqrt(DISH_R ** 2 - SEAT_R ** 2), 0, HEAD_T / 2)


def body(L):
    wires = [section(x, w, t) for x, w, t in profile(L)]
    s = Part.makeLoft(wires, True, True)
    s = s.cut(Part.makeSphere(DISH_R, seat_centre(L)))
    for side in (1, -1):              # round the end's corners on the face: vertical cuts, nothing hangs
        yc = side * (HEAD_W / 2 - RIM_R)
        y0 = yc if side > 0 else -HEAD_W / 2 - 1
        corner = Part.makeBox(RIM_R + 1, RIM_R + 1, HEAD_T + 2, V(L - RIM_R, y0, -1))
        corner = corner.cut(Part.makeCylinder(RIM_R, HEAD_T + 2, V(L - RIM_R, yc, -1)))
        s = s.cut(corner)
    return s


# --- The depth notches ---

def wt_at(L, x):
    """The body's width and thickness at x from its point, between the profile's stations."""
    st = profile(L)
    for (x0, w0, t0), (x1, w1, t1) in zip(st, st[1:]):
        if x0 <= x <= x1:
            f = (x - x0) / (x1 - x0)
            return w0 + (w1 - w0) * f, t0 + (t1 - t0) * f
    raise ValueError(f"x = {x} is off the tee")


def notches(L):
    """[(height showing, x)]: a notch every NOTCH_STEP from NOTCH_FIRST, as long as its V stays NOTCH_MARGIN clear of
    the point. The neck's side isn't trimmed: a NOTCH_FIRST up in the neck fails its check instead."""
    out = []
    h = NOTCH_FIRST
    while NOTCH_STEP > 0 and L - h - NOTCH_D - NOTCH_MARGIN >= TIP_L - 1e-9:
        out.append((h, L - h))
        h += NOTCH_STEP
    return out


def notch_cutter(L, x):
    """A V across the front at x, NOTCH_D below its flat, 45-degree flanks, as wide as the tee: it cuts only where the
    front stands above its point, the flat and the top of the rounded edges, and stops short of the sides."""
    _, t = wt_at(L, x)
    e = 0.3                           # the flanks run on past the surface, so they cross it cleanly
    tri = Part.makePolygon([V(x - NOTCH_D - e, 0, t + e), V(x, 0, t - NOTCH_D), V(x + NOTCH_D + e, 0, t + e),
                            V(x - NOTCH_D - e, 0, t + e)])
    prism = Part.Face(tri).extrude(V(0, HEAD_W + 4, 0))
    prism.translate(V(0, -HEAD_W / 2 - 2, 0))
    return prism


# --- The mark ---

def seg_dist(p, q, a, b):
    """The shortest distance between segments pq and ab in the plane."""
    def pt_seg(o, u, v):
        dx, dy = v[0] - u[0], v[1] - u[1]
        ll = dx * dx + dy * dy
        t = 0.0 if ll == 0 else max(0.0, min(1.0, ((o[0] - u[0]) * dx + (o[1] - u[1]) * dy) / ll))
        return math.hypot(o[0] - u[0] - t * dx, o[1] - u[1] - t * dy)

    def cross(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])
    d1, d2, d3, d4 = cross(a, b, p), cross(a, b, q), cross(p, q, a), cross(p, q, b)
    if d1 * d2 < 0 and d3 * d4 < 0:
        return 0.0
    return min(pt_seg(p, a, b), pt_seg(q, a, b), pt_seg(a, p, q), pt_seg(b, p, q))


def mark_lands(mark, size, w):
    """The narrowest land between two strokes that don't touch (strokes that touch or cross are one groove)."""
    segs = [[(u * size, v * size) for u, v in st] for st in mark["strokes"]]
    worst = (math.inf, None)
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            d = min(seg_dist(p, q, a, b) for p, q in zip(segs[i], segs[i][1:]) for a, b in zip(segs[j], segs[j][1:]))
            if d > 1e-6 and d - w < worst[0]:
                worst = (d - w, (i + 1, j + 1))
    return worst


def mark_solid(L, mark, size, w, depth):
    """The grooves, to cut from the head's face. The unit box is centred on the head's flat, its up toward the
    head's end: u (right) runs to -y, v (up) to +x."""
    xm = L - HEAD_L / 2 - mark_shift()
    z0, h = HEAD_T - depth, depth + 1.0
    pieces = []
    for st in mark["strokes"]:
        pts = [V(xm + (v - 0.5) * size, -(u - 0.5) * size, z0) for u, v in st]
        for p in pts:
            pieces.append(Part.makeCylinder(w / 2, h, p))
        for p, q in zip(pts, pts[1:]):
            d = q - p
            b = Part.makeBox(d.Length, w, h, V(0, -w / 2, 0))
            b.rotate(V(0, 0, 0), V(0, 0, 1), math.degrees(math.atan2(d.y, d.x)))
            b.translate(p)
            pieces.append(b)
    out = pieces[0]
    for p in pieces[1:]:
        out = out.fuse(p)
    return out.removeSplitter()


def mark_shift():
    """The dish eats into the face near the end; centre the mark on what's left of the flat."""
    return dish_bite() / 2


def dish_bite():
    """How far the dish reaches back into the head's front face, along its middle."""
    c = seat_centre(0)
    dz = HEAD_T - c.z
    return -(c.x - math.sqrt(DISH_R ** 2 - dz * dz))


def mark_slack(L, mark, size, w):
    """How far the mark's grooves stay inside the head's flat face, at the tightest place (negative: they leave
    it). Sampled along every stroke every 0.1 mm, against the face's width where each sample is."""
    xm = L - HEAD_L / 2 - mark_shift()
    x_lo, x_hi = L - HEAD_L, L - dish_bite()
    worst = math.inf
    for st in mark["strokes"]:
        pts = [(xm + (v - 0.5) * size, -(u - 0.5) * size) for u, v in st]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / 0.1))
            for k in range(n + 1):
                x, y = x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n
                worst = min(worst, flat_half(L, x) - abs(y) - w / 2, x - w / 2 - x_lo, x_hi - x - w / 2)
    return worst


def tee(L, mark, size=MARK_SIZE, w=STROKE_W, depth=MARK_DEPTH):
    s = body(L)
    for _, x in notches(L):
        s = s.cut(notch_cutter(L, x))
    return s.cut(mark_solid(L, mark, size, w, depth))


# --- Checks on the mesh ---

def export(rep, label, s, name, step=True):
    stl = os.path.join(OUT, name + ".stl")
    m = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.01, AngularDeflection=0.1, Relative=False)
    m.write(stl)
    rep.check(f"{label}: STL one watertight body", Mesh.Mesh(stl).isSolid() and m.countComponents() == 1)
    if step:
        s.exportStep(os.path.join(OUT, name + ".step"))
    return m


def overhang(m, limit_deg=45.0, tol_deg=1.0, bridges_below=0.0, skip=None):
    """Area of faces off the bed that face down flatter than limit_deg, and the flattest such tilt found. Faces lower
    than bridges_below are left out: the roofs of a mark sunk into the face that prints on the bed, which bridge the
    strokes' width. So are faces skip(centre) says bridge themselves (a small round hole's top). The flattest figure
    leaves out facets under 0.01 mm2, the mesher's slivers where two faces meet; the area counts them."""
    flattest, area = 90.0, 0.0
    for f in m.Facets:
        n = f.Normal
        if n.z >= 0 or min(p[2] for p in f.Points) < 0.05 or max(p[2] for p in f.Points) <= bridges_below:
            continue
        if skip is not None and skip(V(*[sum(p[i] for p in f.Points) / 3 for i in range(3)])):
            continue
        tilt = math.degrees(math.acos(min(1.0, -n.z)))
        if f.Area >= 0.01:
            flattest = min(flattest, tilt)
        if tilt < limit_deg - tol_deg:
            area += f.Area
    return area, flattest


def ball_rest(m, L):
    """Lower the ball along the tee's axis onto the head: where it stops, which mesh points it touches, and how far
    those contacts surround the axis (the smallest distance from the axis to their convex hull; negative if the axis
    is outside it, when the ball would roll off)."""
    rb = BALL_D / 2
    zc = HEAD_T / 2
    best, pts = -math.inf, []
    for p in m.Points:
        if p.x < L - 6:
            continue
        rho2 = p.y ** 2 + (p.z - zc) ** 2
        if rho2 >= rb * rb:
            continue
        xc = p.x + math.sqrt(rb * rb - rho2)
        pts.append((xc, p.y, p.z - zc))
        best = max(best, xc)
    touch = [(y, z) for xc, y, z in pts if xc > best - 0.01]
    hull = convex_hull(touch)
    if len(hull) < 3:
        return best, touch, -1.0
    margin = math.inf
    for (y0, z0), (y1, z1) in zip(hull, hull[1:] + hull[:1]):
        # the hull runs anticlockwise: the axis is inside when it's left of every edge
        ex, ez = y1 - y0, z1 - z0
        d = (ex * (0 - z0) - ez * (0 - y0)) / math.hypot(ex, ez)
        margin = min(margin, d)
    return best, touch, margin


def convex_hull(points):
    pts = sorted(set((round(a, 4), round(b, 4)) for a, b in points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def check_tee(rep, label, s, m, L, mark, size, w, depth):
    bb = s.BoundBox
    rep.check(f"{label}: one valid solid", s.isValid() and len(s.Solids) == 1)
    rep.check(f"{label}: within the rules' 4 in ({MAX_LEN} mm)", bb.XLength <= MAX_LEN + 1e-6,
              f"{bb.XLength:.2f} mm long")
    rep.check(f"{label}: the right size (the dish and the rounded corners take the very end)",
              L - 0.2 < bb.XLength <= L + 1e-6 and HEAD_W - 0.5 < bb.YLength <= HEAD_W + 1e-6
              and abs(bb.ZLength - HEAD_T) < 0.01 and abs(bb.ZMin) < 1e-6,
              f"{bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f}")
    area, flattest = overhang(m)
    rep.check(f"{label}: nothing faces down flatter than 45 degrees off the bed", area < 0.01,
              f"{area:.3f} mm2; the flattest is {flattest:.1f} degrees")
    foot = s.common(Part.makeBox(L + 2, HEAD_W + 2, 0.05, V(-1, -HEAD_W / 2 - 1, 0)))
    back = sum(f.Area for f in s.Faces if f.BoundBox.ZMax < 1e-6)
    rep.check(f"{label}: its whole back on the bed, one piece", len(foot.Solids) == 1 and back > 0,
              f"{back:.0f} mm2 on the bed")
    xc, touch, margin = ball_rest(m, L)
    rep.check(f"{label}: the ball rests on the seat's rim, all round the axis", margin >= SEAT_MARGIN,
              f"{len(touch)} contact points, their hull {margin:.2f} mm from the axis at its nearest; the ball's "
              f"bottom {xc - BALL_D / 2 - L:+.2f} mm from the head's end")
    inner = min((math.hypot(y, z) for y, z in touch), default=0.0)
    rep.check(f"{label}: the ball touches only the rim, not the dish's floor", inner >= SEAT_R - 0.3,
              f"its nearest contact {inner:.2f} mm from the axis")
    slack = mark_slack(L, mark, size, w)
    rep.check(f"{label}: the mark inside the head's flat face by {FACE_MARGIN} mm", slack >= FACE_MARGIN - 1e-6,
              f"{slack:.2f} mm at the tightest")
    land, pair = mark_lands(mark, size, w)
    rep.check(f"{label}: every land between strokes at least {MIN_LAND} mm", land >= MIN_LAND,
              f"narrowest {land:.2f} mm, between strokes {pair[0]} and {pair[1]}" if pair else "no separate strokes")
    rep.check(f"{label}: grooves wider than a line and shallower than the head", w >= 0.45 and depth < HEAD_T - SHANK_T,
              f"{w} mm wide, {depth} mm deep")
    check_notches(rep, label, s, L)


def check_notches(rep, label, s, L):
    """Where the notches are, measured on the solid: at each, the section is NOTCH_D lower in front and as wide as
    the shank, its back still on the bed; just either side of it, the whole shank; and nearly all of it left."""
    ns = notches(L)
    x_neck = L - HEAD_L - NECK_L
    placed = all(x - NOTCH_D - NOTCH_MARGIN >= TIP_L - 1e-9 and x + NOTCH_D + NOTCH_MARGIN <= x_neck + 1e-9
                 for _, x in ns)
    rep.check(f"{label}: a notch every {NOTCH_STEP:g} mm of tee showing from {NOTCH_FIRST:g}, each on the straight "
              f"shank, {NOTCH_MARGIN:g} mm clear of the point and the neck", NOTCH_STEP <= 0 or (bool(ns) and placed),
              (", ".join(f"{h:g}" for h, _ in ns) + " mm showing") if ns else "none")
    err, frac = 0.0, 1.0

    def cut_at(x):
        ws = s.slice(V(1, 0, 0), x)
        return ws, Part.Compound(ws).BoundBox
    for _, x in ns:
        w, t = wt_at(L, x)
        ws, bb = cut_at(x)
        err = max(err, abs(bb.YLength - w), abs(bb.ZLength - (t - NOTCH_D)), abs(bb.ZMin))
        for dx in (-(NOTCH_D + 0.5), NOTCH_D + 0.5):
            wf, tf = wt_at(L, x + dx)
            _, bf = cut_at(x + dx)
            err = max(err, abs(bf.YLength - wf), abs(bf.ZLength - tf))
        left = sum(Part.Face(wi).Area for wi in ws) / Part.Face(section(x, w, t)).Area
        frac = min(frac, left)
    rep.check(f"{label}: each notch {NOTCH_D:g} mm into the front only, the sides and the back whole, the whole shank "
              f"either side", err < 0.02, f"off by {err:.3f} mm at most" if ns else "no notches")
    rep.check(f"{label}: at least {MIN_NOTCH_SECTION:.0%} of the shank's section left at each notch",
              frac >= MIN_NOTCH_SECTION, f"{frac:.0%} at the least" if ns else "no notches")

# --- The case ---

def half_width(L, xp):
    """Half the tee's width at xp from its point (the rounded end corners ignored: the pocket clears them)."""
    st = profile(L)
    for (x0, w0, _), (x1, w1, _) in zip(st, st[1:]):
        if x0 <= xp <= x1:
            return (w0 + (w1 - w0) * (xp - x0) / (x1 - x0)) / 2
    return 0.0


def case_rows():
    """The tees in the case, longest first, heads at alternate ends: [(length, forward)]. Forward: head toward +x."""
    out = []
    for L in sorted(LENGTHS, reverse=True):
        for _ in range(CASE_EACH):
            out.append((L, len(out) % 2 == 0))
    return out


def row_layout(rows, il):
    """Each row's centre (y) so neighbouring pockets keep RIB between them everywhere, and the inside's width."""
    xs = [il * k / 400 for k in range(401)]

    def half_at(row, x):
        L, fwd = row
        xp = (x - (il - CLEAR - L)) if fwd else (CLEAR + L - x)
        return half_width(L, xp) + CLEAR if -CLEAR <= xp <= L + CLEAR else 0.0
    ys = [max(half_at(rows[0], x) for x in xs)]
    for a, b in zip(rows, rows[1:]):
        ys.append(ys[-1] + max(half_at(a, x) + half_at(b, x) for x in xs) + RIB)
    return ys, ys[-1] + max(half_at(rows[-1], x) for x in xs), half_at


def pocket(L, fwd, il, yc):
    """A tee's outline grown by CLEAR, as a prism from the floor up through the pockets' walls."""
    st = [(x, w / 2 + CLEAR) for x, w, _ in profile(L)]
    st = [(-CLEAR, st[0][1])] + st + [(L + CLEAR, st[-1][1])]
    pts = []
    for xp, h in st:
        x = (il - CLEAR - L + xp) if fwd else (CLEAR + L - xp)
        pts.append((x, yc + h))
    pts += [(x, 2 * yc - y) for x, y in reversed(pts)]
    clean = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-4:
            clean.append(p)
    wire = Part.makePolygon([V(x, y, CASE_FLOOR) for x, y in clean] + [V(clean[0][0], clean[0][1], CASE_FLOOR)])
    return Part.Face(wire).extrude(V(0, 0, RIB_H + 1))


def cyl_x(y, z, r, x0, x1):
    return Part.makeCylinder(r, x1 - x0, V(x0, y, z), V(1, 0, 0))


def ridge_x(x0, x1, y, z, h, d):
    """A 45-degree ridge along x on a face at y, reaching h in direction d (+1 or -1 in y), 2h tall at its root."""
    pts = [V(x0, y - d * 0.01, z - h), V(x0, y + d * h, z), V(x0, y - d * 0.01, z + h)]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(x1 - x0, 0, 0))


def case_frame(il, iw):
    """The case's planes: x along the tees, y from the front (the lip) to the back (the hinges), z up."""
    z_b = CASE_FLOOR + HEAD_T + HEAD_GAP          # the base's top, where the lid sits
    z_t = z_b + LID_T                             # the lid's top
    f = {"x0": -CASE_WALL, "x1": il + CASE_WALL, "y0": -FRONT_WALL, "y1": iw + CASE_WALL, "z_b": z_b, "z_t": z_t}
    f["z_a"] = z_t - AXIS_DROP                    # the hinge's axis
    f["y_a"] = f["y1"] + KNUCKLE_R + HINGE_CLEAR  # behind the back wall, so the lid's knuckles clear it
    f["y_back"] = f["y_a"] + KNUCKLE_R
    f["z_s"] = z_b - LIP_H + 1.0                  # the snap's ridge, 1 mm above the lip's bottom edge
    xc = (f["x0"] + f["x1"]) / 2
    f["bar"] = (xc - BAR_L / 2, xc + BAR_L / 2)
    f["y_bar"] = (f["y0"] + LIP_T + LIP_CLEAR, f["y0"] + LIP_T + LIP_CLEAR + BAR_T)
    return f


def bar_estimate(f):
    """The sprung bar as a beam built in at both ends under a load spread along it (the ridge runs nearly its whole
    length): its stiffness, the push as the ridge passes, the pull to open over a 45-degree ramp with friction, and
    the strain at its ends. Model estimates, not measurements: the coupon sets the numbers."""
    i = f["z_b"] * BAR_T ** 3 / 12
    k = 384 * E_ABS * i / BAR_L ** 3
    push = k * SNAP
    a = math.radians(45)
    pull = push * (math.sin(a) + MU * math.cos(a)) / (math.cos(a) - MU * math.sin(a))
    strain = 16 * SNAP * BAR_T / BAR_L ** 2
    return k, push, pull, strain


def hinges(x0, x1, fits):
    """Each hinge, left then right: its pin's span along x (flush with the case's end, pushed in from there), the
    lid's knuckle (the pin's middle third), the slot it turns in, and its holes' sizes. The base holds the pin's outer
    thirds."""
    out = []
    for side, (press, free) in zip(("left", "right"), fits):
        p0, p1 = (x0, x0 + PIN_L) if side == "left" else (x1 - PIN_L, x1)
        a, b = p0 + PIN_L / 3, p0 + 2 * PIN_L / 3
        out.append({"side": side, "pin": (p0, p1), "knuckle": (a + KNUCKLE_GAP / 2, b - KNUCKLE_GAP / 2),
                    "slot": (a - KNUCKLE_GAP / 2, b + KNUCKLE_GAP / 2), "press": press, "free": free})
    return out


def round_front(s, f, r=CASE_R):
    for cx, sx in ((f["x0"] + r, -1), (f["x1"] - r, 1)):
        cy = f["y0"] + r
        bx = cx if sx > 0 else cx - r - 1
        corner = Part.makeBox(r + 1, r + 1, 100, V(bx, cy - r - 1, -10))
        s = s.cut(corner.cut(Part.makeCylinder(r, 100, V(cx, cy, -10))))
    return s


def case_parts(il, rows, fits=((PIN_PRESS, PIN_FREE),) * 2, through=False):
    """The base and the lid, closed, as they sit (the base prints this way up; the lid prints on its top). through:
    the pins' holes run the barrel's length, so a pin pushed in at one end drives the other out (the coupon's, so
    its pins come back out)."""
    ys, iw = (row_layout(rows, il)[:2]) if rows else ([], COUPON_CASE[1])
    f = case_frame(il, iw)
    x0, x1, y0, y1 = f["x0"], f["x1"], f["y0"], f["y1"]
    z_b, z_t, z_a, y_a, yb = f["z_b"], f["z_t"], f["z_a"], f["y_a"], f["y_back"]
    r = KNUCKLE_R
    hs = hinges(x0, x1, fits)

    # the base: a box, and a barrel along its back that holds the pins (cut flat by the lid's top)
    base = Part.makeBox(x1 - x0, y1 - y0, z_b, V(x0, y0, 0))
    spine = Part.makeBox(x1 - x0, y_a - y1 + 0.01, z_b, V(x0, y1 - 0.01, 0))
    spine = spine.fuse(cyl_x(y_a, z_a, r, x0, x1)).fuse(Part.makeBox(x1 - x0, r, z_a, V(x0, y_a, 0)))
    spine = spine.common(Part.makeBox(x1 - x0, yb - y1 + 1, z_t, V(x0, y1 - 0.5, 0)))
    base = base.fuse(spine)
    for h in hs:
        s0, s1 = h["slot"]                        # the lid's knuckle turns here, over a ledge
        z_l = z_a - r - HINGE_CLEAR
        base = base.cut(Part.makeBox(s1 - s0, yb - y1 + 1, z_t + 1 - z_l, V(s0, y1, z_l)))
        p0, p1 = h["pin"]                         # the pin's hole: open at the case's end, blind at the other
        b0, b1 = (p0 - 1, p1) if h["side"] == "left" else (p0, p1 + 1)
        if through:
            b0, b1 = (x0 - 1, (x0 + x1) / 2) if h["side"] == "left" else ((x0 + x1) / 2, x1 + 1)
        base = base.cut(cyl_x(y_a, z_a, h["press"] / 2, b0, b1))
    # the bay over the pockets' walls, and the pockets
    base = base.cut(Part.makeBox(il, iw, z_t, V(0, 0, CASE_FLOOR + (RIB_H if rows else 0))))
    for (L, fwd), yc in zip(rows, ys):
        base = base.cut(pocket(L, fwd, il, yc))
    # the front: a rabbet for the lid's lip. In the middle the bar, freed by a recess in front of it (where a nail
    # lifts the lip) and a round-ended slot behind it through the floor; the groove for the lip's ridge is in its face
    lx0, lx1 = x0 + CASE_R, x1 - CASE_R
    yr = y0 + LIP_T + LIP_CLEAR
    z_r = z_b - LIP_H - LIP_CLEAR
    base = base.cut(Part.makeBox(lx1 - lx0, yr - y0 + 1, z_t, V(lx0, y0 - 1, z_r)))
    bx0, bx1 = f["bar"]
    base = base.cut(Part.makeBox(BAR_L, yr - y0 + 1, z_t + 2, V(bx0, y0 - 1, -1)))
    rs, ys0 = BAR_SLOT / 2, yr + BAR_T
    slot = Part.makeBox(BAR_L - BAR_SLOT, BAR_SLOT, z_t + 2, V(bx0 + rs, ys0, -1))
    for cx in (bx0 + rs, bx1 - rs):
        slot = slot.fuse(Part.makeCylinder(rs, z_t + 2, V(cx, ys0 + rs, -1)))
    base = base.cut(slot)
    base = base.cut(ridge_x(bx0 + 1, bx1 - 1, yr, f["z_s"], SNAP + 0.1, 1))
    base = round_front(base, f).removeSplitter()

    # the lid: a plate to the hinge's axis, cut clear of the barrel except where its knuckles are
    lid = Part.makeBox(x1 - x0, y_a - y0, LID_T, V(x0, y0, z_b))
    clear = cyl_x(y_a, z_a, r + HINGE_CLEAR, x0 - 1, x1 + 1)
    for h in hs:
        s0, s1 = h["slot"]
        clear = clear.cut(Part.makeBox(s1 - s0, 4 * r, 4 * r, V(s0, y_a - 2 * r, z_a - 2 * r)))
    lid = lid.cut(clear)
    for h in hs:
        k0, k1 = h["knuckle"]
        kn = cyl_x(y_a, z_a, r, k0, k1).common(Part.makeBox(k1 - k0, 2 * r + 2, z_t, V(k0, y_a - r - 1, 0)))
        lid = lid.fuse(kn)
        lid = lid.cut(cyl_x(y_a, z_a, h["free"] / 2, k0 - 1, k1 + 1))
    lip = Part.makeBox(lx1 - lx0 - 2 * LIP_CLEAR, LIP_T, LIP_H + 0.01, V(lx0 + LIP_CLEAR, y0, z_b - LIP_H))
    lip = lip.fuse(ridge_x(bx0 + 2, bx1 - 2, y0 + LIP_T, f["z_s"], SNAP, 1))
    lid = round_front(lid.fuse(lip), f).removeSplitter()
    if len(set(fits)) > 1:                        # which hinge has which fit: dimples in the floor beside each
        for i, h in enumerate(hs):
            xm = (h["pin"][0] + h["pin"][1]) / 2
            for j in range(i + 1):
                base = base.cut(Part.makeSphere(0.9, V(xm + 3 * (j - i / 2), iw / 2, CASE_FLOOR + 0.3)))
    return base, lid, iw, ys, f, hs


def lid_mark_size(f):
    """The lid's mark: LID_MARK high, or less if it's too wide to stay LID_EDGE inside the lid's top."""
    room = min((f["x1"] - f["x0"] - 2 * LID_EDGE - LID_STROKE) / CASE_MARK["width"], f["y1"] - f["y0"] - 2 * LID_EDGE - LID_STROKE)
    return min(LID_MARK, room)


def lid_mark_edge(f):
    """How far the lid's mark stays inside the lid's top, at the nearest stroke."""
    size = lid_mark_size(f)
    xm, ym, w = (f["x0"] + f["x1"]) / 2, (f["y0"] + f["y1"]) / 2, CASE_MARK["width"]
    pts = [(xm + (u - w / 2) * size, ym + (v - 0.5) * size) for st in CASE_MARK["strokes"] for u, v in st]
    return min(min(x - f["x0"], f["x1"] - x, y - f["y0"], f["y1"] - y) for x, y in pts) - LID_STROKE / 2


def lid_mark(lid, f):
    """The case's mark, big, in the middle of the lid's top, read from the front: up toward the hinges."""
    size, w, depth = lid_mark_size(f), LID_STROKE, MARK_DEPTH
    xm, ym, z_top = (f["x0"] + f["x1"]) / 2, (f["y0"] + f["y1"]) / 2, f["z_t"]
    half = CASE_MARK["width"] / 2
    pieces = []
    for st in CASE_MARK["strokes"]:
        pts = [V(xm + (u - half) * size, ym + (v - 0.5) * size, z_top - depth) for u, v in st]
        for p in pts:
            pieces.append(Part.makeCylinder(w / 2, depth + 1, p))
        for p, q in zip(pts, pts[1:]):
            d = q - p
            b = Part.makeBox(d.Length, w, depth + 1, V(0, -w / 2, 0))
            b.rotate(V(0, 0, 0), V(0, 0, 1), math.degrees(math.atan2(d.y, d.x)))
            b.translate(p)
            pieces.append(b)
    cut = pieces[0]
    for p in pieces[1:]:
        cut = cut.fuse(p)
    return lid.cut(cut)


def to_bed(s):
    t = s.copy()
    t.translate(V(0, 0, -t.BoundBox.ZMin))
    return t


def lid_to_print(lid):
    """The lid on its top, as it prints: the mark on the plate's face, the knuckles on their flats."""
    t = lid.copy()
    t.rotate(V(0, 0, 0), V(1, 0, 0), 180)
    return to_bed(t)


def opened(lid, f, deg):
    """The lid turned open about the hinges' axis by deg (its front rises)."""
    t = lid.copy()
    t.rotate(V(0, f["y_a"], f["z_a"]), V(1, 0, 0), -deg)
    return t


def check_case(rep, label, base, lid, il, iw, rows, ys, f, hs):
    rep.check(f"{label}: base and lid each one valid solid", base.isValid() and lid.isValid()
              and len(base.Solids) == 1 and len(lid.Solids) == 1)
    shut = lid.common(base).Volume
    rep.check(f"{label}: shut, the lid touches the base nowhere it shouldn't", shut < 0.01, f"{shut:.3f} mm3")
    # opening: first the lip's ridge rides over the bar (the click: the bar is all it may touch), then nothing at all
    bx0, bx1 = f["bar"]
    by0, by1 = f["y_bar"]
    on_bar, released, free, worst = True, None, None, 0.0
    for deg in [k / 2 for k in range(1, 21)] + list(range(12, 151, 2)):
        hit = opened(lid, f, deg).common(base)
        if hit.Volume <= 0.01:
            released = released or deg
            free = deg
            continue
        if released is not None:
            break
        bb = hit.BoundBox
        worst = max(worst, hit.Volume)
        on_bar = on_bar and bb.XMin >= bx0 - 1e-6 and bb.XMax <= bx1 + 1e-6 and bb.YMin >= by0 - SNAP - 1e-6 \
            and bb.YMax <= by1 + 1e-6
    rep.check(f"{label}: it clicks: opening, the lip's ridge pushes the bar in, and nothing else is in the way",
              on_bar and worst > 0.01 and released is not None,
              f"up to {worst:.3f} mm3 in the way, all of it on the bar; the ridge is past it at {released} degrees")
    stop = None
    if free is not None and free >= 110:
        for deg in range(free + 1, 181):
            hit = opened(lid, f, deg).common(base)
            if hit.Volume > 0.01:
                c = hit.BoundBox.Center
                stop = f"; it stops at {deg} degrees, {c.y - f['y_a']:+.1f} mm behind and {c.z - f['z_a']:+.1f} mm " \
                       f"above the axis ({'the barrel' if c.y > f['y_a'] else 'in front of the axis'})"
                break
    rep.check(f"{label}: then it opens past 110 degrees without touching", free is not None and free >= 110,
              f"clear from {released} to {free} degrees" + (stop or "; nothing stops it before 180"))
    k, push, pull, strain = bar_estimate(f)
    rep.check(f"{label}: the bar bends at most 1 % (within its layers), a click of 5 to 20 N (estimates)",
              strain <= 0.01 and 5 <= pull <= 20,
              f"{k:.0f} N/mm, {push:.1f} N to push it {SNAP} mm, about {pull:.0f} N to open; strain {strain:.2%}")
    for h in hs:
        p0, p1 = h["pin"]
        pin = cyl_x(f["y_a"], f["z_a"], PIN_D / 2, p0, p1)
        hit = pin.common(base).Volume + pin.common(lid).Volume
        rep.check(f"{label}: the {h['side']} pin (5 x {PIN_L:g} mm) passes base, knuckle and base, flush with the end",
                  hit < 0.01 and f["x0"] - 1e-6 <= p0 and p1 <= f["x1"] + 1e-6,
                  f"press {h['press']} in the base, free {h['free']} in the lid; overlap {hit:.3f} mm3")
        (k0, k1), (s0, s1) = h["knuckle"], h["slot"]
        walls = [pin_wall(base, (p0 + s0) / 2, f), pin_wall(lid, (k0 + k1) / 2, f), pin_wall(base, (s1 + p1) / 2, f)]
        rep.check(f"{label}: the {h['side']} hinge's holes closed, with at least {MIN_PIN_WALL} mm round each "
                  "(measured on the solids at each third's middle)",
                  all(w is not None and w >= MIN_PIN_WALL for w in walls),
                  "base, knuckle, base: " + ", ".join("open" if w is None else f"{w:.2f} mm" for w in walls))
    if rows:
        tees = seated_tees(il, rows, ys)
        hit = max(t.common(base).Volume for t in tees)
        rep.check(f"{label}: every tee seats in its pocket with nothing in the way", hit < 0.01,
                  f"{len(tees)} tees; the worst overlap {hit:.3f} mm3")
        top = max(t.BoundBox.ZMax for t in tees)
        lid_hit = max(t.common(lid).Volume for t in tees)
        rep.check(f"{label}: the shut lid clears the heads", lid_hit < 0.01 and top <= f["z_b"] - HEAD_GAP + 1e-6,
                  f"{f['z_b'] - top:.2f} mm above them")
        rep.check(f"{label}: a head stands proud of the pockets' walls, to pinch", HEAD_T - RIB_H >= 3.0,
                  f"{HEAD_T - RIB_H:.1f} mm")
        _, _, half_at = row_layout(rows, il)
        xs = [il * k / 400 for k in range(401)]
        least = min(ys[i + 1] - ys[i] - half_at(rows[i], x) - half_at(rows[i + 1], x)
                    for i in range(len(rows) - 1) for x in xs) if len(rows) > 1 else RIB
        rep.check(f"{label}: at least {RIB} mm of wall between pockets", least >= RIB - 1e-6, f"{least:.2f} mm")
    # as they print: the base as it sits; the lid turned over about x (y and z negated), then lowered onto the bed
    r_hole = max(max(h["press"], h["free"]) for h in hs) / 2 + 0.05
    zl = lid.BoundBox.ZMax
    for name, s, bridges, (ya, za) in (("base", to_bed(base), 0.0, (f["y_a"], f["z_a"])),
                                       ("lid", lid_to_print(lid), MARK_DEPTH + 0.01, (-f["y_a"], zl - f["z_a"]))):
        m = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.15, Relative=False)
        area, flattest = overhang(m, bridges_below=bridges,
                                  skip=lambda c, ya=ya, za=za: math.hypot(c.y - ya, c.z - za) <= r_hole)
        rep.check(f"{label} {name}: nothing faces down flatter than 45 degrees as it prints", area < 0.05,
                  f"{area:.3f} mm2; the flattest {flattest:.1f} degrees; the pin holes' tops bridge themselves"
                  + ("; so do the mark's roofs on the plate face" if bridges else ""))


def pin_wall(solid, x, f):
    """The least plastic round the pin's hole, from the solid's section at x: None if the hole isn't a closed wire of
    its own (it breaks through somewhere)."""
    ya, za = f["y_a"], f["z_a"]
    wires = [w for w in solid.slice(V(1, 0, 0), x) if w.isClosed()]

    def holds(w):                                 # the axis inside the wire's box, in y and z (the wire lies at x)
        bb = w.BoundBox
        return bb.YMin < ya < bb.YMax and bb.ZMin < za < bb.ZMax
    around = sorted((w for w in wires if holds(w)), key=lambda w: w.BoundBox.DiagonalLength)
    if len(around) < 2 or around[0].BoundBox.DiagonalLength > 2 * KNUCKLE_R:
        return None
    hole = around[0]
    return min(hole.distToShape(w)[0] for w in wires if not w.isSame(hole))


def seated_tees(il, rows, ys, marked=False):
    """The tees where they lie in the case: forward ones with the head toward +x, the others turned round. Each
    length's tees take the set's marks in turn."""
    tees, seen = [], {}
    for (L, fwd), yc in zip(rows, ys):
        k = seen[L] = seen.get(L, -1) + 1
        t = tee(L, TEE_MARKS[k % len(TEE_MARKS)]) if marked else body(L)
        if not fwd:
            t.rotate(V(0, 0, 0), V(0, 0, 1), 180)
            t.translate(V(CLEAR + L, yc, CASE_FLOOR))
        else:
            t.translate(V(il - CLEAR - L, yc, CASE_FLOOR))
        tees.append(t)
    return tees


def assembly_mesh(parts, path):
    """Several parts in one mesh, for renders (out/ref/): not a print file."""
    m = Mesh.Mesh()
    for s in parts:
        m.addMesh(MeshPart.meshFromShape(Shape=s, LinearDeflection=0.02, AngularDeflection=0.15, Relative=False))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    m.write(path)


def main():
    rep = Report("report")
    rep.check("the seat's sphere is smaller than the ball, so the ball sits on the rim", DISH_R < BALL_D / 2)
    marks = TEE_MARKS + ([CASE_MARK] if CASE_MARK not in TEE_MARKS else [])
    rep.check("the mark's strokes are a stroke list", all(len(st) >= 2 for mk in marks for st in mk["strokes"]),
              ", ".join(f"{len(mk['strokes'])} strokes in {mk['id']}" for mk in marks))
    for L in LENGTHS:
        for mk in TEE_MARKS:  # one mark: tee-54; a set's: tee-54-<mark>
            name = f"tee-{L:g}" + (f"-{mk['id']}" if len(TEE_MARKS) > 1 else "")
            s = tee(L, mk)
            m = export(rep, name, s, name)
            check_tee(rep, name, s, m, L, mk, MARK_SIZE, STROKE_W, MARK_DEPTH)
            rep.part(name, length=round(L, 2), inches=round(L / 25.4, 3), volume_mm3=round(s.Volume, 1),
                     grams_abs=round(s.Volume / 1000 * 1.05, 2), mark=mk["id"], mark_mm=MARK_SIZE,
                     notches_mm=[round(h, 2) for h, _ in notches(L)])

    Lc = sorted(LENGTHS)[len(LENGTHS) // 2]
    cut_x = Lc - HEAD_L - NECK_L - COUPON_SHANK
    # one mark: its head at three sizes; a set's: each mark's head at MARK_SIZE
    heads = [(f"coupon-head-{z:g}", TEE_MARKS[0], z) for z in COUPON_SIZES] if len(TEE_MARKS) == 1 else \
        [(f"coupon-head-{mk['id']}", mk, MARK_SIZE) for mk in TEE_MARKS]
    for name, mk, size in heads:
        s = tee(Lc, mk, size).common(Part.makeBox(Lc, 50, 50, V(cut_x, -25, -1)))
        s.translate(V(-cut_x, 0, 0))
        m = export(rep, name, s, name, step=False)
        rep.check(f"{name}: one valid solid", s.isValid() and len(s.Solids) == 1)
        land, _ = mark_lands(mk, size, STROKE_W)
        slack = mark_slack(Lc, mk, size, STROKE_W)
        rep.check(f"{name}: the mark {FACE_MARGIN} mm inside the face, every land at least {MIN_LAND} mm",
                  land >= MIN_LAND and slack >= FACE_MARGIN - 1e-6,
                  f"narrowest land {land:.2f} mm; {slack:.2f} mm inside the face at the tightest")
        area, flattest = overhang(m)
        rep.check(f"{name}: nothing faces down flatter than 45 degrees", area < 0.01, f"{area:.3f} mm2")
        rep.part(name, length=round(s.BoundBox.XLength, 2), mark=mk["id"], mark_mm=size)

    il = max(LENGTHS) + 2 * CLEAR
    rows = case_rows()
    base, lid, iw, ys, f, hs = case_parts(il, rows)
    lid = lid_mark(lid, f)
    check_case(rep, "case", base, lid, il, iw, rows, ys, f, hs)
    land, _ = mark_lands(CASE_MARK, lid_mark_size(f), LID_STROKE)
    rep.check(f"case lid: the mark's lands at least {MIN_LAND} mm", land >= MIN_LAND, f"{land:.2f} mm")
    edge = lid_mark_edge(f)
    rep.check(f"case lid: the mark at least {LID_EDGE:g} mm inside the lid's top", edge >= LID_EDGE - 1e-6,
              f"{CASE_MARK['id']}, {lid_mark_size(f):.1f} mm high; {edge:.1f} mm from the nearest edge")
    export(rep, "case base", to_bed(base), "case-base")
    export(rep, "case lid", lid_to_print(lid), "case-lid")
    assembly_mesh([base, opened(lid, f, 100)] + seated_tees(il, rows, ys, marked=True),
                  os.path.join(OUT, "ref", "case-open.stl"))
    assembly_mesh([base, lid], os.path.join(OUT, "ref", "case-shut.stl"))
    assembly_mesh(seated_tees(il, rows, ys, marked=True), os.path.join(OUT, "ref", "case-tees.stl"))  # the site's
    bb = base.fuse(lid).BoundBox
    rep.part("case", outside=[round(bb.XLength, 1), round(bb.YLength, 1), round(bb.ZLength, 1)],
             tees=[f"{L:g}" for L, _ in rows], pins=f"{len(hs)} x 5 x {PIN_L:g} mm",
             grams_base=round(base.Volume / 1000 * 1.05, 1), grams_lid=round(lid.Volume / 1000 * 1.05, 1))

    cb, cl, ciw, _, cf, chs = case_parts(COUPON_CASE[0], [], fits=COUPON_FITS, through=True)
    check_case(rep, "case coupon", cb, cl, COUPON_CASE[0], ciw, [], [], cf, chs)
    export(rep, "case coupon base", to_bed(cb), "coupon-case-base", step=False)
    export(rep, "case coupon lid", lid_to_print(cl), "coupon-case-lid", step=False)
    return rep.finish()


rc = 2
try:
    rc = main()
except Exception:
    traceback.print_exc()
    print("build failed with an exception")
sys.stdout.flush()
sys.stderr.flush()
os._exit(rc)
