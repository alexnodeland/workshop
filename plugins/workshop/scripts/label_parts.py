"""Give every copy on a test plate its own printed label, and catch a test plate whose copies carry none.

    L="${CLAUDE_PLUGIN_ROOT}/scripts/label_parts.py"
    K="uv run --no-project --with manifold3d==4.0.0 python -I $L"   # the cut needs manifold3d, fetched by uv

    $K add coupon-fit0.15.stl --text 0.15        # -> labelled/coupon-fit0.15.label-0.15.stl beside it
    $K add plate.3mf --object "strip A=6" --object "strip B=9.4"   # every object as an STL, two labelled
    python3 -I "$L" check plate.3mf              # exit 1 when a test plate has a copy without a label
    python3 -I "$L" glyphs                       # the characters a label can use

`add` debosses a short label into the side of the part that faces up on the bed: the highest flat face it fits on,
centred, running along the part's long side, and slid along it until all of the label, and a margin around it, lies
over solid material for the label's whole depth and a floor under it. A label over a hole prints as nothing. When no
place fits it refuses and changes nothing. It writes the labelled part as a new STL whose name carries the label,
`<name>.label-<text>.stl`: a name is the one thing Bambu Studio's command-line slicer keeps from an STL, so the
project it exports names each copy with its label, and `check` can see it.

`check` reads a 3MF's names, never its geometry. A plate is a test plate when its file, its own name or any object
on it has a word such as coupon, test, copy or strip in its name, or when any object on it is already labelled; then
every object on it needs a label. `hook` is the same check as a Claude Code hook, before bambu_open and before a
shell command that opens a 3MF: it asks the person, and only the person can say yes to an unlabelled test plate.

The letters are drawn with strokes, built in: capitals 3.7 mm tall and strokes 0.75 mm wide at the default size of
5 mm, the capital height and stem width of the 5 mm bold label that read clearly on a real print. Everything here is
the standard library except the cut itself, which runs manifold3d (and numpy) under uv.
"""

import argparse
import importlib
import json
import math
import re
import shlex
import struct
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

MANIFOLD = "manifold3d==4.0.0"
CORE = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"
PROD = "{http://schemas.microsoft.com/3dmanufacturing/production/2015/06}"
MODEL = "3D/3dmodel.model"
SETTINGS = "Metadata/model_settings.config"
IDENTITY = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0)
MAX_ENTRY = 1 << 30  # a 3MF entry or an STL bigger than 1 GiB is refused

# The label. In December 2026 a label of Noto Sans SC Bold at 5 mm (em), debossed 0.4 mm into the side facing up,
# read clearly on an X2D with a 0.4 mm nozzle. Measured from that font at 5 mm: capitals 3.71 mm tall, stems 0.74 mm
# wide, bars 0.62 mm. The built-in strokes copy the capitals and stems; the letter shapes have not been printed yet.
SIZE = 5.0     # mm, like a font size: capitals are CAP of it
CAP = 0.74     # capital height / size: 3.7 mm at 5 mm
STROKE = 0.15  # stroke width / size: 0.75 mm at 5 mm, nearly two 0.42 mm lines, so the slicer keeps every groove open
MIN_STROKE = 0.5  # a groove narrower than this closes up: the golf marks' STROKE_W, "more than a line (0.42)"
LAND = 0.14    # plastic between two letters / size: 0.7 mm at 5 mm, more than a line, so letters don't run together
DEPTH = 0.4    # mm deep: the depth that printed
MARGIN = 0.8   # mm of solid kept around the label: two lines of wall between the groove and any edge or hole
FLOOR = 0.4    # mm of solid kept under the groove
STEP = 1.0     # mm between the places tried, sliding away from the centre
ARC = 12.0     # degrees per segment of a letter's curve
ROUND = 8      # segments in each half circle of a stroke's round end

# A plate is a test plate when a name on it has one of these words (whole words: "latest" is not "test").
TEST_WORDS = {"coupon", "coupons", "test", "tests", "testplate", "copy", "copies", "strip", "strips", "ladder",
              "ladders", "sample", "samples", "trial", "trials", "swatch", "swatches"}
MARK = re.compile(r"\.label-\S", re.IGNORECASE)  # the label in a name: <name>.label-<text>[.stl]


class Refused(Exception):
    """Something this script won't do; the message says why."""


# ---------------------------------------------------------------------------------------------------------------
# The letters: strokes, as centrelines in a box whose capitals run from y 0 to y 1
# ---------------------------------------------------------------------------------------------------------------
def arc(cx, cy, rx, ry, a0, a1):
    """Points along an ellipse from angle a0 to a1, in degrees, counter-clockwise when a1 > a0."""
    n = max(2, math.ceil(abs(a1 - a0) / ARC))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _glyphs():
    g = {
        " ": [],
        "0": [arc(0.3, 0.7, 0.3, 0.3, 0, 180) + arc(0.3, 0.3, 0.3, 0.3, 180, 360) + [(0.6, 0.7)]],
        "1": [[(0.0, 0.78), (0.27, 1.0), (0.27, 0.0)]],
        "2": [arc(0.3, 0.7, 0.3, 0.3, 165, -35) + [(0.0, 0.0), (0.6, 0.0)]],
        "3": [arc(0.3, 0.75, 0.28, 0.25, 155, -90) + arc(0.3, 0.25, 0.3, 0.25, 90, -155), [(0.12, 0.5), (0.3, 0.5)]],
        "4": [[(0.46, 0.0), (0.46, 1.0), (0.0, 0.3), (0.62, 0.3)]],
        "5": [[(0.55, 1.0), (0.08, 1.0), (0.05, 0.53)] + arc(0.3, 0.31, 0.3, 0.31, 140, -150)],
        "6": [arc(0.62, 0.3, 0.62, 0.7, 97, 180) + arc(0.3, 0.3, 0.3, 0.3, 180, 540)],
        "7": [[(0.0, 1.0), (0.6, 1.0), (0.18, 0.0)]],
        "8": [arc(0.3, 0.765, 0.25, 0.235, -90, 270) + arc(0.3, 0.265, 0.3, 0.265, 90, 450)],
        "A": [[(0.0, 0.0), (0.33, 1.0), (0.66, 0.0)], [(0.12, 0.34), (0.54, 0.34)]],
        "B": [[(0.0, 0.0), (0.0, 1.0), (0.32, 1.0)] + arc(0.32, 0.76, 0.24, 0.24, 90, -90) + [(0.0, 0.52)],
              [(0.0, 0.52), (0.35, 0.52)] + arc(0.35, 0.26, 0.27, 0.26, 90, -90) + [(0.0, 0.0)]],
        "C": [arc(0.36, 0.5, 0.36, 0.5, 50, 310)],
        "D": [[(0.0, 0.0), (0.0, 1.0), (0.22, 1.0)] + arc(0.22, 0.5, 0.38, 0.5, 90, -90) + [(0.0, 0.0)]],
        "E": [[(0.55, 1.0), (0.0, 1.0), (0.0, 0.0), (0.55, 0.0)], [(0.0, 0.52), (0.45, 0.52)]],
        "F": [[(0.55, 1.0), (0.0, 1.0), (0.0, 0.0)], [(0.0, 0.52), (0.45, 0.52)]],
        "G": [arc(0.36, 0.5, 0.36, 0.5, 55, 355) + [(0.72, 0.46), (0.42, 0.46)]],
        "H": [[(0.0, 0.0), (0.0, 1.0)], [(0.6, 0.0), (0.6, 1.0)], [(0.0, 0.52), (0.6, 0.52)]],
        "I": [[(0.15, 0.0), (0.15, 1.0)], [(0.0, 1.0), (0.3, 1.0)], [(0.0, 0.0), (0.3, 0.0)]],  # serifs: not a 1
        "J": [[(0.45, 1.0), (0.45, 0.28)] + arc(0.225, 0.28, 0.225, 0.28, 0, -180)],
        "K": [[(0.0, 0.0), (0.0, 1.0)], [(0.58, 1.0), (0.0, 0.36)], [(0.2, 0.58), (0.6, 0.0)]],
        "L": [[(0.0, 1.0), (0.0, 0.0), (0.52, 0.0)]],
        "M": [[(0.0, 0.0), (0.0, 1.0), (0.36, 0.32), (0.72, 1.0), (0.72, 0.0)]],
        "N": [[(0.0, 0.0), (0.0, 1.0), (0.6, 0.0), (0.6, 1.0)]],
        "O": [arc(0.38, 0.5, 0.38, 0.5, 0, 360)],
        "P": [[(0.0, 0.0), (0.0, 1.0), (0.32, 1.0)] + arc(0.32, 0.74, 0.27, 0.26, 90, -90) + [(0.0, 0.48)]],
        "S": [arc(0.3, 0.75, 0.29, 0.25, 25, 270) + arc(0.3, 0.25, 0.3, 0.25, 90, -155)],
        "T": [[(0.0, 1.0), (0.62, 1.0)], [(0.31, 1.0), (0.31, 0.0)]],
        "U": [[(0.0, 1.0), (0.0, 0.3)] + arc(0.3, 0.3, 0.3, 0.3, 180, 360) + [(0.6, 1.0)]],
        "V": [[(0.0, 1.0), (0.32, 0.0), (0.64, 1.0)]],
        "W": [[(0.0, 1.0), (0.2, 0.0), (0.41, 0.72), (0.62, 0.0), (0.82, 1.0)]],
        "X": [[(0.0, 0.0), (0.6, 1.0)], [(0.0, 1.0), (0.6, 0.0)]],
        "Y": [[(0.0, 1.0), (0.31, 0.48), (0.62, 1.0)], [(0.31, 0.48), (0.31, 0.0)]],
        "Z": [[(0.0, 1.0), (0.6, 1.0), (0.0, 0.0), (0.6, 0.0)]],
        ".": [[(0.0, 0.0)]],
        ",": [[(0.06, 0.04), (0.0, -0.16)]],
        ":": [[(0.0, 0.0)], [(0.0, 0.55)]],
        "-": [[(0.0, 0.45), (0.36, 0.45)]],
        "+": [[(0.0, 0.45), (0.5, 0.45)], [(0.25, 0.2), (0.25, 0.7)]],
        "=": [[(0.0, 0.3), (0.5, 0.3)], [(0.0, 0.62), (0.5, 0.62)]],
        "/": [[(0.0, 0.0), (0.42, 1.0)]],
        "(": [arc(0.45, 0.5, 0.45, 0.6, 125, 235)],
    }
    g["9"] = [[(0.6 - x, 1.0 - y) for x, y in s] for s in g["6"]]
    g["Q"] = g["O"] + [[(0.46, 0.24), (0.78, -0.06)]]
    g["R"] = g["P"] + [[(0.32, 0.48), (0.6, 0.0)]]
    g[")"] = [[(-x, y) for x, y in s] for s in g["("]]
    return g


GLYPHS = _glyphs()


def label_strokes(text, size=SIZE):
    """The label's strokes as centrelines in mm, its capitals centred on (0, 0), reading along +x; and the stroke
    width. Lower case prints as capitals."""
    text = text.strip().upper()
    if not text:
        raise Refused("an empty label")
    missing = sorted({c for c in text if c not in GLYPHS})
    if missing:
        raise Refused(f"no letter for {' '.join(repr(c) for c in missing)}: a label may use "
                      f"{''.join(sorted(c for c in GLYPHS if c != ' '))} and spaces")
    stroke = max(MIN_STROKE, STROKE * size)
    unit = CAP * size - stroke  # mm per glyph unit: centrelines span the capitals less a stroke
    gap = (stroke + LAND * size) / unit
    x, lines = 0.0, []
    for i, c in enumerate(text):
        pts = [p for s in GLYPHS[c] for p in s]
        lo = min((p[0] for p in pts), default=0.0)
        hi = max((p[0] for p in pts), default=0.3)
        for s in GLYPHS[c]:
            lines.append([(x + px - lo, py) for px, py in s])
        x += hi - lo + (gap if i < len(text) - 1 else 0.0)
    return [[((px - x / 2) * unit, (py - 0.5) * unit) for px, py in s] for s in lines], stroke


def capsule(p, q, r):
    """A stroke's outline from p to q, r wide each side with round ends, counter-clockwise."""
    th = math.atan2(q[1] - p[1], q[0] - p[0]) if p != q else 0.0
    out = []
    for c, a0 in ((q, th - math.pi / 2), (p, th + math.pi / 2)):
        out += [(c[0] + r * math.cos(a0 + math.pi * k / ROUND), c[1] + r * math.sin(a0 + math.pi * k / ROUND))
                for k in range(ROUND + 1)]
    return out


def label_outlines(text, size=SIZE, angle=0.0):
    """The label as polygons (counter-clockwise; they overlap, read as their union), turned `angle` degrees about
    its centre; and its length and height in mm."""
    lines, stroke = label_strokes(text, size)
    polys = []
    for s in lines:
        for p, q in zip(s, s[1:]) if len(s) > 1 else [(s[0], s[0])]:
            polys.append(capsule(p, q, stroke / 2))
    xs = [x for poly in polys for x, _ in poly]
    ys = [y for poly in polys for _, y in poly]
    length, height = max(xs) - min(xs), max(ys) - min(ys)
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    return [[(x * ca - y * sa, x * sa + y * ca) for x, y in poly] for poly in polys], length, height


def slug(text):
    """The label as it goes into a file name."""
    return re.sub(r"[^A-Za-z0-9.+-]+", "_", text.strip()).strip("_") or "label"


# ---------------------------------------------------------------------------------------------------------------
# Names: which plates are test plates, and which copies carry a label
# ---------------------------------------------------------------------------------------------------------------
def labelled(name):
    return bool(MARK.search(name or ""))


def test_words(name):
    """The test words in a name, whole words only, its file extension and label left out."""
    name = re.sub(r"(?i)\.(stl|3mf|step|stp|obj)$", "", name or "")
    name = MARK.split(name)[0] if labelled(name) else name
    return sorted({w for w in re.findall(r"[a-z]+", name.lower()) if w in TEST_WORDS})


def parse_xml(data, name):
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise Refused(f"{name} declares a DOCTYPE or entities, which no 3MF needs: not reading it")
    return ET.fromstring(data)


class Package:
    """A 3MF, opened read-only."""

    def __init__(self, path):
        self.path = Path(path)
        try:
            self.zip = zipfile.ZipFile(path)
        except (OSError, zipfile.BadZipFile) as e:
            raise Refused(f"{path}: not a 3MF ({e})") from e
        self.docs = {}
        self.names, self.subtypes, self.plates = {}, {}, []
        if SETTINGS in self.zip.namelist():
            cfg = self.xml(SETTINGS)
            for o in cfg.iter("object"):
                meta = {m.get("key"): m.get("value") for m in o.findall("metadata")}
                self.names[o.get("id")] = meta.get("name")
                for part in o.findall("part"):
                    self.subtypes[(o.get("id"), part.get("id"))] = part.get("subtype") or "normal_part"
            for p in cfg.iter("plate"):
                meta = {m.get("key"): m.get("value") for m in p.findall("metadata")}
                ids = []
                for inst in p.iter("model_instance"):
                    m = {x.get("key"): x.get("value") for x in inst.findall("metadata")}
                    if m.get("object_id") is not None:
                        ids.append(m["object_id"])
                self.plates.append({"id": meta.get("plater_id") or str(len(self.plates) + 1),
                                    "name": meta.get("plater_name") or "", "objects": ids})

    def read(self, name):
        name = name.lstrip("/")
        try:
            info = self.zip.getinfo(name)
        except KeyError:
            raise Refused(f"the 3MF has no {name}") from None
        if info.file_size > MAX_ENTRY:
            raise Refused(f"{name} unpacks to {info.file_size} bytes: not reading it")
        return self.zip.read(info)

    def xml(self, name):
        name = name.lstrip("/")
        if name not in self.docs:
            self.docs[name] = parse_xml(self.read(name), name)
        return self.docs[name]

    def objects(self, part):
        return {o.get("id"): o for o in self.xml(part).iter(CORE + "object")}

    def items(self):
        """The build items: (object id, transform)."""
        build = self.xml(MODEL).find(CORE + "build")
        return [(i.get("objectid"), matrix(i.get("transform")))
                for i in (build.iter(CORE + "item") if build is not None else [])]

    def name(self, oid):
        obj = self.objects(MODEL).get(oid)
        return self.names.get(oid) or (obj.get("name") if obj is not None else None) or f"object {oid}"

    def plate_list(self):
        """Each plate: its id, name and the names of the objects on it. A 3MF without Bambu Studio's plates is one
        plate of every build item. Build items no plate lists (the command-line slicer can leave a plate's list
        empty) go on the only plate, or, with several, in a group of their own, so none goes unchecked."""
        items = [o for o, _ in self.items()]
        if not self.plates:
            return [{"id": "1", "name": "", "objects": [self.name(o) for o in items]}]
        plates = [dict(p, objects=list(p["objects"])) for p in self.plates]
        listed = {o for p in plates for o in p["objects"]}
        rest = [o for o in dict.fromkeys(items) if o not in listed]
        if rest and len(plates) == 1:
            plates[0]["objects"] += rest
        elif rest:
            plates.append({"id": "?", "name": "objects no plate lists", "objects": rest})
        return [dict(p, objects=[self.name(o) for o in p["objects"]]) for p in plates]

    def meshes(self, part, oid, t, top, depth=0):
        """An object's meshes as lists of triangles in the frame of `t`, components followed into other model
        files; Bambu Studio's modifier, negative and support parts left out."""
        if depth > 16:
            raise Refused("components nested more than 16 deep")
        obj = self.objects(part).get(oid)
        if obj is None:
            raise Refused(f"no object {oid} in {part}")
        mesh = obj.find(CORE + "mesh")
        if mesh is not None:
            verts, faces = mesh.find(CORE + "vertices"), mesh.find(CORE + "triangles")
            if verts is None or faces is None:
                raise Refused(f"object {oid} in {part} has a mesh without vertices or triangles")
            vs = [apply(t, (float(v.get("x")), float(v.get("y")), float(v.get("z"))))
                  for v in verts.iter(CORE + "vertex")]
            tris = []
            for tr in faces.iter(CORE + "triangle"):
                idx = (int(tr.get("v1")), int(tr.get("v2")), int(tr.get("v3")))
                if any(i < 0 or i >= len(vs) for i in idx):
                    raise Refused(f"object {oid} in {part} names a vertex it doesn't have")
                tris.append(tuple(vs[i] for i in idx))
            return [tris]
        out = []
        comps = obj.find(CORE + "components")
        for c in comps.iter(CORE + "component") if comps is not None else []:
            cid = c.get("objectid")
            if depth == 0 and self.subtypes.get((top, cid), "normal_part") != "normal_part":
                continue
            out += self.meshes(c.get(PROD + "path") or part, cid, compose(matrix(c.get("transform")), t), top,
                               depth + 1)
        return out


def matrix(text):
    """A 3MF transform: 12 numbers, m00 m01 m02 m10 m11 m12 m20 m21 m22 m30 m31 m32, for row vectors."""
    if not text:
        return IDENTITY
    vals = tuple(float(v) for v in text.split())
    if len(vals) != 12:
        raise Refused(f"a transform with {len(vals)} numbers, not 12")
    return vals


def apply(t, p):
    x, y, z = p
    return (x * t[0] + y * t[3] + z * t[6] + t[9],
            x * t[1] + y * t[4] + z * t[7] + t[10],
            x * t[2] + y * t[5] + z * t[8] + t[11])


def compose(a, b):
    """The transform that applies a, then b."""
    o = apply(b, (0.0, 0.0, 0.0))
    rows = [apply(b, a[i:i + 3]) for i in (0, 3, 6)]
    rows = [tuple(r[k] - o[k] for k in range(3)) for r in rows]
    return (*rows[0], *rows[1], *rows[2], *apply(b, a[9:12]))


def check_plates(path):
    """For each plate of a 3MF: whether it is a test plate and why, and its objects with and without a label."""
    pkg = Package(path)
    file_words = test_words(re.sub(r"(?i) copy(?: \d+)?(?=\.3mf$)", "", Path(path).name))  # Finder's "X copy.3mf"
    report = []
    for p in pkg.plate_list():
        why = []
        if file_words:
            why.append(f"the file's name says {', '.join(file_words)}")
        if test_words(p["name"]):
            why.append(f"the plate's name says {', '.join(test_words(p['name']))}")
        obj_words = sorted({w for n in p["objects"] for w in test_words(n)})
        if obj_words:
            why.append(f"its objects' names say {', '.join(obj_words)}")
        done = [n for n in p["objects"] if labelled(n)]
        if done:
            why.append("some of its objects are labelled")
        report.append({"plate": p["id"], "name": p["name"], "test": bool(why) and bool(p["objects"]), "why": why,
                       "labelled": done, "unlabelled": [n for n in p["objects"] if not labelled(n)]})
    return report


def problems(report):
    return [p for p in report if p["test"] and p["unlabelled"]]


def describe(path, bad):
    """One sentence per test plate that has unlabelled copies."""
    out = []
    for p in bad:
        plate = f"plate {p['plate']}" + (f" ({p['name']})" if p["name"] else "")
        names = ", ".join(p["unlabelled"][:8]) + (f" and {len(p['unlabelled']) - 8} more" if len(p["unlabelled"]) > 8 else "")
        n, total = len(p["unlabelled"]), len(p["unlabelled"]) + len(p["labelled"])
        out.append(f"{Path(path).name}, {plate}, is a test plate ({'; '.join(p['why'])}), and {n} of its {total} "
                   f"pieces carry no printed label: {names}.")
    return " ".join(out)


# ---------------------------------------------------------------------------------------------------------------
# The hook: before bambu_open, and before a shell command that opens a 3MF
# ---------------------------------------------------------------------------------------------------------------
def plates_to_open(event):
    """The 3MF files this tool call would open."""
    tool, inp = event.get("tool_name", ""), event.get("tool_input") or {}
    if tool.endswith("__bambu_open"):
        f = inp.get("file")
        return [f] if isinstance(f, str) and f else []
    if tool != "Bash":
        return []
    cmd = inp.get("command") or ""
    if not isinstance(cmd, str) or ".3mf" not in cmd.lower():
        return []
    try:
        words = shlex.split(cmd)
    except ValueError:
        words = cmd.split()
    if not any(w == "open" or w.endswith("/open") for w in words) or "-R" in words or "--reveal" in words:
        return []  # open -R only shows the file in Finder
    cwd = Path(event.get("cwd") or ".")
    return [str(cwd / Path(w).expanduser()) for w in words if w.lower().endswith(".3mf")]


def hook(stdin):
    """Claude Code's PreToolUse hook. Prints a decision when a test plate has copies without a label, else nothing.
    Input it can't read lets the call through: the person's own prompts are the safeguard that counts."""
    try:
        event = json.loads(stdin)
        found = []
        for f in plates_to_open(event):
            if Path(f).is_file():
                bad = problems(check_plates(f))
                if bad:
                    found.append(describe(f, bad))
    except Exception as e:  # never block on a file or an event this check can't read
        print(f"label_parts.py hook: not checked ({type(e).__name__}: {e})", file=sys.stderr)
        return 0
    if not found:
        return 0
    what = " ".join(found)
    fix = ("Each copy on a test plate gets its own label, debossed into the side facing up (label_parts.py add, "
           "in the fits-and-tolerances skill), then the plate is sliced again and the new project opened.")
    if event.get("permission_mode") in ("bypassPermissions", "dontAsk"):
        # Claude Code may not ask anyone in these modes, so the check refuses outright.
        decision = {"permissionDecision": "deny",
                    "permissionDecisionReason": f"Refused by the workshop plugin's label check: {what} {fix} Only "
                    "the person can choose to print it unlabelled, by approving this check's prompt in a permission "
                    "mode that asks them. Tell them; don't open it another way."}
    else:
        decision = {"permissionDecision": "ask",
                    "permissionDecisionReason": f"Workshop label check: {what} Approve only to print it without "
                    "labels; decline to have the pieces labelled first.",
                    "additionalContext": f"The workshop plugin's label check asked the person before opening this "
                    f"plate: {what} {fix} Only the person can approve opening it unlabelled; never open it "
                    "another way."}
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **decision}}))
    return 0


# ---------------------------------------------------------------------------------------------------------------
# STL
# ---------------------------------------------------------------------------------------------------------------
def read_stl(path):
    """An STL's triangles, as ((x, y, z), (x, y, z), (x, y, z)), binary or ASCII."""
    path = Path(path)
    if path.stat().st_size > MAX_ENTRY:
        raise Refused(f"{path} is over 1 GiB: not reading it")
    data = path.read_bytes()
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        if len(data) == 84 + 50 * n:
            out = []
            for k in range(n):
                v = struct.unpack_from("<12f", data, 84 + 50 * k)
                out.append((v[3:6], v[6:9], v[9:12]))
            return out
    text = data.decode("ascii", "replace")
    if not text.lstrip().startswith("solid"):
        raise Refused(f"{path}: not an STL")
    nums = [tuple(float(c) for c in m) for m in re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", text)]
    if not nums or len(nums) % 3:
        raise Refused(f"{path}: an ASCII STL whose vertices don't make whole triangles")
    return [tuple(nums[i:i + 3]) for i in range(0, len(nums), 3)]


def write_stl(path, tris, header):
    """A binary STL, its header naming the label (never starting "solid", which reads as ASCII)."""
    head = header.encode("ascii", "replace")[:80].ljust(80, b" ")
    out = bytearray(head + struct.pack("<I", len(tris)))
    for a, b, c in tris:
        u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        ln = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
        out += struct.pack("<12fH", n[0] / ln, n[1] / ln, n[2] / ln, *a, *b, *c, 0)
    Path(path).write_bytes(bytes(out))


def bounds(tris):
    lo = [min(p[k] for t in tris for p in t) for k in range(3)]
    hi = [max(p[k] for t in tris for p in t) for k in range(3)]
    return lo, hi


def faces_up(tris, min_area):
    """The heights of flat faces that look straight up, highest first, each with its area; those under min_area mm2
    left out."""
    area = {}
    for a, b, c in tris:
        u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        ln = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
        if ln > 0 and n[2] / ln > 0.9999:
            z = round((a[2] + b[2] + c[2]) / 3, 3)
            area[z] = area.get(z, 0.0) + ln / 2
    return [(z, s) for z, s in sorted(area.items(), reverse=True) if s >= min_area]


def offsets(half, step):
    """0, then +step, -step, +2 step ... up to half; none when half < 0."""
    if half < -1e-9:
        return []
    out, k = [0.0], 1
    while k * step <= half:
        out += [k * step, -k * step]
        k += 1
    return out


def file_name(name, text=None):
    """An object's STL file name: its name made safe for a file, and its label when it has one."""
    stem = re.sub(r"(?i)\.(stl|3mf|step|stp|obj)$", "", name)
    stem = re.sub(r"[\x00-\x1f/\\:]+", "-", stem).strip(" .") or "object"
    return f"{stem}.label-{slug(text)}.stl" if text is not None else f"{stem}.stl"


# ---------------------------------------------------------------------------------------------------------------
# The cut (manifold3d)
# ---------------------------------------------------------------------------------------------------------------
def kernel():
    try:
        mf = importlib.import_module("manifold3d")
        np = importlib.import_module("numpy")
    except ImportError:
        raise Refused(f"the cut needs {MANIFOLD}: run this as `uv run --no-project --with {MANIFOLD} python -I "
                      "label_parts.py add ...`") from None
    return mf, np


def solid(mf, np, tris, what):
    v = np.asarray(tris, dtype=np.float32).reshape(-1, 3)
    verts, inv = np.unique(v, axis=0, return_inverse=True)
    faces = inv.reshape(-1, 3).astype(np.uint32)
    faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
    try:
        mesh = mf.Mesh(vert_properties=np.ascontiguousarray(verts), tri_verts=np.ascontiguousarray(faces)).merge()
        m = mf.Manifold(mesh)
    except Exception as e:  # manifold3d raises its own error types
        raise Refused(f"{what} is not one closed solid ({e}): fix the mesh in the build that made it") from None
    if m.is_empty() or m.volume() <= 0:
        raise Refused(f"{what} is not one closed solid (it has no volume, or it is inside out): fix the mesh in the "
                      "build that made it")
    return m


def place_label(mf, np, part, tris, text, size, depth, margin, floor, step, angle=None, top=None):
    """Where the label fits: the highest face up that holds it (or `top`), centred, then slid along the part's long
    side, then across it. Returns the cut part and where the label went, or raises Refused."""
    lo, hi = bounds(tris)
    lx, ly = hi[0] - lo[0], hi[1] - lo[1]
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    angles = [angle] if angle is not None else ([90.0, 0.0] if ly > lx else [0.0, 90.0])
    _, length, height = label_outlines(text, size, 0.0)
    if top is not None:
        levels = [(top, None)]
    else:
        levels = faces_up(tris, length * height * 0.5)
    tried = []
    for z, _area in levels:
        z_lo = z - depth - floor
        if z_lo < lo[2] - 1e-6:
            tried.append(f"the face at z {z:.2f} is too thin for a {depth} mm label over a {floor} mm floor")
            continue
        slab = part ^ mf.Manifold.cube([lx + 2, ly + 2, z - z_lo]).translate([lo[0] - 1, lo[1] - 1, z_lo])
        for a in angles:
            polys, _, _ = label_outlines(text, size, a)
            mark = mf.CrossSection([np.asarray(p, dtype=float) for p in polys])
            grown = mark.offset(margin, mf.JoinType.Round)
            test = grown.extrude(z - z_lo).translate([0.0, 0.0, z_lo])
            above = mark.extrude(1.0).translate([0.0, 0.0, z + 1e-3])
            along = (1.0, 0.0) if a % 180 == 0 else (0.0, 1.0)
            # how far the label can move each way and keep its margin inside the part's outline
            half_along = (lx if along[0] else ly) / 2 - length / 2 - margin
            half_across = (ly if along[0] else lx) / 2 - height / 2 - margin
            for d_across in offsets(half_across, step):
                for d_along in offsets(half_along, step):
                    dx = cx + d_along * along[0] + d_across * along[1]
                    dy = cy + d_along * along[1] + d_across * along[0]
                    t = test.translate([dx, dy, 0.0])
                    if (t - slab).volume() > 1e-3 * t.volume():
                        continue
                    if (above.translate([dx, dy, 0.0]) ^ part).volume() > 1e-3:
                        continue
                    cut = mark.extrude(depth + 0.01).translate([dx, dy, z - depth])
                    return part - cut, {"x": round(dx, 2), "y": round(dy, 2), "z": round(z, 2), "angle": a,
                                        "moved": round(math.hypot(dx - cx, dy - cy), 2), "length": round(length, 2),
                                        "height": round(height, 2)}
        tried.append(f"no place on the face at z {z:.2f} holds it clear of holes and edges")
    if not levels:
        tried.append("no face up is as big as the label")
    raise Refused(f"the label {text!r} ({length:.1f} x {height:.1f} mm, kept {margin} mm from every edge and hole) "
                  f"fits nowhere: {'; '.join(tried)}. Use shorter text, a smaller --size, or --top for another face")


def to_triangles(np, m):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(float)
    t = np.asarray(mesh.tri_verts)
    out = []
    for a, b, c in t:
        tri = (tuple(v[a]), tuple(v[b]), tuple(v[c]))
        u, w = np.subtract(tri[1], tri[0]), np.subtract(tri[2], tri[0])
        if np.linalg.norm(np.cross(u, w)) > 1e-12:  # collapsed triangles dropped before an STL is written
            out.append(tri)
    return out


def label_one(tris, name, text, args, mf, np):
    if labelled(name):
        raise Refused(f"{name} already carries a label")
    part = solid(mf, np, tris, name)
    cut, where = place_label(mf, np, part, tris, text, args.size, args.depth, args.margin, args.floor, args.step,
                             args.angle, args.top)
    return to_triangles(np, cut), where


# ---------------------------------------------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------------------------------------------
def cmd_add(args):
    src = Path(args.file)
    if args.size < SIZE:
        print(f"note: --size {args.size} is smaller than the {SIZE} mm label that read clearly on a print",
              file=sys.stderr)
    if src.suffix.lower() == ".stl":
        if not args.text or args.object:
            raise Refused("an STL takes --text TEXT (and no --object)")
        jobs = [(src.name, read_stl(src), args.text)]
        out = Path(args.out) if args.out else src.parent / "labelled"
    elif src.suffix.lower() == ".3mf":
        if args.text or not args.object:
            raise Refused("a 3MF takes --object 'NAME=TEXT' for each object to label (and no --text)")
        jobs = objects_to_write(src, args.object)
        out = Path(args.out) if args.out else src.parent / f"{src.stem}-labelled"
    else:
        raise Refused(f"{src}: an STL or a 3MF, please")
    for _, _, text in jobs:
        if text is not None:
            label_strokes(text, args.size)  # every label's letters exist, before any cutting
    mf, np = kernel()
    results = []
    for name, tris, text in jobs:
        if text is None:
            results.append((file_name(name), tris, None))
            continue
        cut, where = label_one(tris, name, text, args, mf, np)
        results.append((file_name(name, text), cut, (text, where)))
    out.mkdir(parents=True, exist_ok=True)
    for fname, tris, info in results:
        header = f"label_parts.py: label {info[0]!r}" if info else "label_parts.py: no label"
        write_stl(out / fname, tris, header)
        if info:
            text, w = info
            print(f"{out / fname}: {text!r}, {w['length']} x {w['height']} mm, {'along y' if w['angle'] % 180 else 'along x'}, "
                  f"centred at x {w['x']}, y {w['y']} on the face at z {w['z']}"
                  + (f", {w['moved']} mm from the middle to clear a hole or an edge" if w["moved"] else ", in the middle"))
        else:
            print(f"{out / fname}: no label")
    if src.suffix.lower() == ".3mf":
        print("Slice these STLs again with --arrange 0 (they keep the plate's positions), then check the new project.")
    return 0


def objects_to_write(path, wanted):
    """Every build item of a 3MF as (name, triangles in the plate's frame, label or None)."""
    pkg = Package(path)
    rows, seen = [], {}
    for oid, t in pkg.items():
        name = pkg.name(oid)
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name = f"{name} {seen[name]}"
        parts = pkg.meshes(MODEL, oid, t, oid)
        rows.append((name, parts))
    asks = {}
    for spec in wanted:
        if "=" not in spec:
            raise Refused(f"--object {spec!r}: give it as NAME=TEXT")
        key, text = spec.rsplit("=", 1)
        names = [n for n, _ in rows]
        hits = [n for n in names if n == key or re.sub(r"(?i)\.stl$", "", n) == key]
        hits = hits or [n for n in names if key.lower() in n.lower()]
        if len(hits) != 1:
            raise Refused(f"--object {key!r} matches {len(hits)} objects; the plate has: {', '.join(names)}")
        asks[hits[0]] = text
    jobs = []
    for name, parts in rows:
        text = asks.get(name)
        if len(parts) != 1:
            raise Refused(f"{name} has {len(parts)} parts (a piece in several filaments): cut its label in the build "
                          "that made it and name its STL <name>.label-<text>.stl, or label each part's STL")
        jobs.append((name, parts[0], text))
    return jobs


def cmd_check(args):
    worst = 0
    for f in args.files:
        report = check_plates(f)
        for p in report:
            title = f"{f}: plate {p['plate']}" + (f" ({p['name']})" if p["name"] else "")
            if not p["test"]:
                n = len(p["labelled"]) + len(p["unlabelled"])
                print(f"{title}: not a test plate ({n} object{'' if n == 1 else 's'})")
                continue
            state = "every piece labelled" if not p["unlabelled"] else f"{len(p['unlabelled'])} without a label"
            print(f"{title}: a test plate ({'; '.join(p['why'])}): {state}")
            for n in p["labelled"]:
                print(f"  labelled    {n}")
            for n in p["unlabelled"]:
                print(f"  NO LABEL    {n}")
        if problems(report):
            worst = 1
    if worst:
        print("Label each copy (label_parts.py add) so it names itself; a position on the bed is only a backup.",
              file=sys.stderr)
    return worst


def cmd_glyphs(_args):
    print("".join(sorted(c for c in GLYPHS if c != " ")) + " and spaces; lower case prints as capitals")
    return 0


def cmd_hook(_args):
    return hook(sys.stdin.read())


def parser():
    p = argparse.ArgumentParser(prog="label_parts.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog="Run `label_parts.py <command> --help` for each command's options.")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("add", help="deboss a label into the side facing up (needs manifold3d)",
                       description="Debosses a label into the side of a part that faces up on the bed and writes "
                       "it as a new STL named <name>.label-<text>.stl. An STL keeps its own position; a 3MF's objects "
                       "are each written as an STL in the plate's frame, those named by --object labelled, ready to "
                       "slice again with --arrange 0. Refuses, and writes nothing, when a label fits nowhere.")
    s.add_argument("file", metavar="FILE.stl|FILE.3mf")
    s.add_argument("--text", help="the label, for an STL: a few characters (label_parts.py glyphs lists them)")
    s.add_argument("--object", action="append", default=[], metavar="NAME=TEXT",
                   help="for a 3MF: an object (its name, or a part of it) and its label; repeat for each")
    s.add_argument("--out", help="the folder to write into (default: labelled/ beside an STL, <name>-labelled/ "
                   "beside a 3MF)")
    s.add_argument("--size", type=float, default=SIZE, help=f"mm, like a font size: capitals are {CAP:.2f} of it "
                   f"({SIZE})")
    s.add_argument("--depth", type=float, default=DEPTH, help=f"how deep, mm ({DEPTH})")
    s.add_argument("--margin", type=float, default=MARGIN, help=f"solid kept around the label, mm ({MARGIN})")
    s.add_argument("--floor", type=float, default=FLOOR, help=f"solid kept under it, mm ({FLOOR})")
    s.add_argument("--step", type=float, default=STEP, help=f"mm between the places tried ({STEP})")
    s.add_argument("--angle", type=float, choices=(0.0, 90.0, 180.0, 270.0),
                   help="turn the label 0, 90, 180 or 270 degrees (default: along the long side)")
    s.add_argument("--top", type=float, metavar="Z", help="the face to cut into, by its height (default: the "
                   "highest face up that holds the label)")
    s.set_defaults(run=cmd_add)

    s = sub.add_parser("check", help="exit 1 when a test plate in a 3MF has a copy without a label",
                       description="Reads each 3MF's names (never its geometry) and says, per plate, whether it is "
                       "a test plate and which objects carry a label. Exits 1 when a test plate has an object without "
                       "one.")
    s.add_argument("files", nargs="+", metavar="FILE.3mf")
    s.set_defaults(run=cmd_check)

    s = sub.add_parser("glyphs", help="the characters a label can use")
    s.set_defaults(run=cmd_glyphs)

    s = sub.add_parser("hook", help="Claude Code's PreToolUse hook (reads the event on stdin)")
    s.set_defaults(run=cmd_hook)
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return args.run(args)
    except Refused as e:
        print(f"label_parts.py: {e}", file=sys.stderr)
        return 1
    except (OSError, ET.ParseError, ValueError, TypeError, zipfile.BadZipFile) as e:
        print(f"label_parts.py: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
