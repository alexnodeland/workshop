"""label_parts.py, run for real: the letters, the names, the plate check and the hook on 3MFs built here, and the cut
itself on small parts built here. No network, no Bambu Studio, no printer.

    python3 -I -m unittest discover -s tests

Everything but the cut is the standard library and runs everywhere. The cut needs manifold3d: its tests run the script
through `uv run --offline` with the pinned version, and skip where uv or that version isn't on the machine (CI has
neither, so there they skip).
"""

import contextlib
import importlib.util
import io
import json
import math
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "plugins" / "workshop" / "scripts" / "label_parts.py"
HEAD = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
        'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">')


def load():
    sys.dont_write_bytecode = True  # no __pycache__ in the plugin's scripts/
    spec = importlib.util.spec_from_file_location("label_parts", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lp = load()


def run(*args, stdin=None):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, args)], input=stdin, capture_output=True,
                          text=True, check=False, timeout=120)


# ---------------------------------------------------------------------------------------------------------------
# Small closed meshes, built by hand
# ---------------------------------------------------------------------------------------------------------------
def signed_volume(vs, tris):
    return sum(a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])
               for a, b, c in ((vs[i], vs[j], vs[k]) for i, j, k in tris)) / 6


def outward(vs, tris):
    """The triangles wound so the solid's volume comes out positive."""
    return tris if signed_volume(vs, tris) > 0 else [(a, c, b) for a, b, c in tris]


def quads(qs):
    return [t for a, b, c, d in qs for t in ((a, b, c), (a, c, d))]


def box(x0, y0, z0, x1, y1, z1):
    vs = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    return vs, outward(vs, quads([(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]))


def frame(outer, hole, z0, z1):
    """A plate with a rectangular hole through it: outer and hole are (x0, y0, x1, y1)."""
    def ring(r):
        x0, y0, x1, y1 = r
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    o, h = ring(outer), ring(hole)
    vs = [(x, y, z) for z in (z0, z1) for x, y in o + h]  # 0-3 outer, 4-7 hole at z0; 8-11 and 12-15 at z1
    qs = []
    for i in range(4):
        j = (i + 1) % 4
        qs += [(8 + i, 8 + j, 12 + j, 12 + i), (i, 4 + i, 4 + j, j),  # top and bottom rings
               (i, j, 8 + j, 8 + i), (4 + j, 4 + i, 12 + i, 12 + j)]  # outer walls, the hole's walls
    return vs, outward(vs, quads(qs))


def step_block():
    """An L in x and z, 20 deep in y: a 4 mm wide ridge 8 mm tall at x 0-4, and a floor 3 mm tall out to x 30."""
    prof = [(0, 0), (30, 0), (30, 3), (4, 3), (4, 8), (0, 8)]
    vs = [(x, y, z) for y in (0, 20) for x, z in prof]
    tris = [(0, k, k + 1) for k in range(1, 5)] + [(6, 6 + k + 1, 6 + k) for k in range(1, 5)]  # the two ends, fans
    for i in range(6):
        j = (i + 1) % 6
        tris += quads([(j, i, 6 + i, 6 + j)])
    return vs, outward(vs, tris)


def write_stl(path, mesh):
    vs, tris = mesh
    lp.write_stl(path, [tuple(vs[i] for i in t) for t in tris], "test part")
    return path


def stl_volume(path):
    tris = lp.read_stl(path)
    vs = [p for t in tris for p in t]
    return signed_volume(vs, [(3 * k, 3 * k + 1, 3 * k + 2) for k in range(len(tris))])


def faces_at(path, z):
    """The up-facing triangles of an STL at height z (to 0.01 mm): a groove's floor."""
    return [t for t in lp.read_stl(path)
            if all(abs(p[2] - z) < 0.01 for p in t)
            and (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) > 0]


def mesh_xml(vs, tris):
    v = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in vs)
    t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tris)
    return f"<mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh>"


def bambu_3mf(path, objects, plates=None, plate_names=None):
    """A 3MF as Bambu Studio's command-line slicer writes one: each object a component in its own model file, its
    name in model_settings.config, the plates listing their objects. objects: [(name, mesh, (dx, dy))]."""
    model, files, cfg = [], {}, []
    for k, (name, mesh, _) in enumerate(objects):
        oid, mid = 2 * k + 2, 2 * k + 1
        model.append(f'<object id="{oid}" type="model"><components><component p:path="/3D/Objects/object_{mid}.model" '
                     f'objectid="{mid}" transform="1 0 0 0 1 0 0 0 1 0 0 1"/></components></object>')
        files[f"3D/Objects/object_{mid}.model"] = (HEAD + f'<resources><object id="{mid}" type="model">'
                                                   f"{mesh_xml(*mesh)}</object></resources></model>")
        cfg.append(f'<object id="{oid}"><metadata key="name" value="{name}"/><metadata key="extruder" value="1"/>'
                   f'<part id="{mid}" subtype="normal_part"><metadata key="name" value="{name}"/></part></object>')
    items = "".join(f'<item objectid="{2 * k + 2}" transform="1 0 0 0 1 0 0 0 1 {dx} {dy} -1" printable="1"/>'
                    for k, (_, _, (dx, dy)) in enumerate(objects))
    plates = plates or [list(range(len(objects)))]
    for n, members in enumerate(plates):
        name = (plate_names or [""] * len(plates))[n]
        inst = "".join(f'<model_instance><metadata key="object_id" value="{2 * k + 2}"/>'
                       '<metadata key="instance_id" value="0"/></model_instance>' for k in members)
        cfg.append(f'<plate><metadata key="plater_id" value="{n + 1}"/><metadata key="plater_name" value="{name}"/>'
                   f"{inst}</plate>")
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("3D/3dmodel.model", HEAD + "<resources>" + "".join(model) + f"</resources><build>{items}</build></model>")
        for name, text in files.items():
            z.writestr(name, text)
        z.writestr("Metadata/model_settings.config", '<?xml version="1.0" encoding="UTF-8"?><config>' + "".join(cfg)
                   + "</config>")
    return path


def plain_3mf(path, names):
    """A 3MF as most other tools write one: meshes inline, each object named by its own attribute, no plates."""
    vs, tris = box(0, 0, 0, 10, 10, 2)
    objs = "".join(f'<object id="{k + 1}" type="model" name="{n}">{mesh_xml(vs, tris)}</object>' for k, n in enumerate(names))
    items = "".join(f'<item objectid="{k + 1}" transform="1 0 0 0 1 0 0 0 1 {20 * k} 0 0"/>' for k in range(len(names)))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("3D/3dmodel.model", HEAD + f"<resources>{objs}</resources><build>{items}</build></model>")
    return path


def event(tool, **inp):
    return {"tool_name": tool, "tool_input": inp, "permission_mode": "default"}


def hook(ev):
    r = run("hook", stdin=json.dumps(ev) if not isinstance(ev, str) else ev)
    out = json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else None
    return r, out


# ---------------------------------------------------------------------------------------------------------------
# The letters
# ---------------------------------------------------------------------------------------------------------------
class Letters(unittest.TestCase):
    def test_capitals_and_strokes_match_the_label_that_printed(self):
        # Noto Sans SC Bold at 5 mm: capitals 3.71 mm, stems 0.74 mm (measured, see SIZE in the script)
        _, length, height = lp.label_outlines("H", 5.0)
        self.assertAlmostEqual(height, 3.7, places=2)
        lines, stroke = lp.label_strokes("H", 5.0)
        self.assertAlmostEqual(stroke, 0.75)
        self.assertAlmostEqual(length, 0.6 * (3.7 - 0.75) + 0.75, places=2)

    def test_a_small_label_keeps_its_grooves_open(self):
        _, stroke = lp.label_strokes("A", 2.0)
        self.assertEqual(stroke, lp.MIN_STROKE)

    def test_every_letter_draws_and_stays_in_its_lines(self):
        for c in lp.GLYPHS:
            with self.subTest(c=c):
                if c == " ":
                    self.assertEqual(lp.GLYPHS[c], [])
                    continue
                pts = [p for s in lp.GLYPHS[c] for p in s]
                self.assertTrue(pts)
                self.assertTrue(all(-0.2 <= y <= 1.0001 for _, y in pts), c)
                self.assertTrue(all(-0.5 <= x <= 0.85 for x, _ in pts), c)

    def test_letters_never_run_into_each_other(self):
        # the centrelines of neighbours stay a stroke and a land apart (bounding boxes, so this is the worst case)
        lines, stroke = lp.label_strokes("HH", 5.0)
        left = max(x for s in lines[:3] for x, _ in s)
        right = min(x for s in lines[3:] for x, _ in s)
        self.assertAlmostEqual(right - left, stroke + lp.LAND * 5.0, places=6)

    def test_lower_case_prints_as_capitals_and_the_label_is_centred(self):
        self.assertEqual(lp.label_strokes("fit 0.1"), lp.label_strokes("FIT 0.1"))
        polys, length, height = lp.label_outlines("FIT 0.1")
        xs = [x for p in polys for x, _ in p]
        ys = [y for p in polys for _, y in p]
        self.assertAlmostEqual(min(xs) + max(xs), 0.0, places=6)
        self.assertAlmostEqual(min(ys) + max(ys), 0.0, places=6)

    def test_a_turned_label_swaps_its_length_and_height(self):
        polys, length, height = lp.label_outlines("0.15", 5.0, 90.0)
        xs = [x for p in polys for x, _ in p]
        ys = [y for p in polys for _, y in p]
        self.assertAlmostEqual(max(ys) - min(ys), length, places=6)
        self.assertAlmostEqual(max(xs) - min(xs), height, places=6)

    def test_strokes_are_counter_clockwise_with_round_ends(self):
        for p, q in [((0, 0), (3, 0)), ((1, 1), (1, 1))]:
            c = lp.capsule(p, q, 0.375)
            area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, c[1:] + c[:1])) / 2
            self.assertGreater(area, 0)
            self.assertTrue(all(abs(math.dist(v, p) - 0.375) < 1e-9 or abs(math.dist(v, q) - 0.375) < 1e-9 for v in c))

    def test_refuses_a_letter_it_has_not_got_and_an_empty_label(self):
        with self.assertRaisesRegex(lp.Refused, "no letter for '€'"):
            lp.label_strokes("5€")
        with self.assertRaisesRegex(lp.Refused, "empty"):
            lp.label_strokes("  ")

    def test_glyphs_lists_what_a_label_can_use(self):
        r = run("glyphs")
        self.assertEqual(r.returncode, 0)
        self.assertIn("0123456789", r.stdout)
        self.assertIn("ABCDEFGHIJKLMNOPQRSTUVWXYZ", r.stdout)


# ---------------------------------------------------------------------------------------------------------------
# Names
# ---------------------------------------------------------------------------------------------------------------
class Names(unittest.TestCase):
    def test_test_words_are_whole_words(self):
        self.assertEqual(lp.test_words("gridfinity-lip-coupons-x3.3mf"), ["coupons"])
        self.assertEqual(lp.test_words("text strip 6 copy 1: characters 6.0 mm"), ["copy", "strip"])
        self.assertEqual(lp.test_words("TestPlate"), ["testplate"])
        for name in ("latest-bin.stl", "contest.3mf", "stripe.stl", "copyright", "x2d-hotend-bin-2x1x3u-x1.3mf"):
            with self.subTest(name=name):
                self.assertEqual(lp.test_words(name), [])

    def test_a_label_is_read_from_a_name_and_not_counted_as_a_test_word(self):
        self.assertTrue(lp.labelled("coupon-fit0.15.label-0.15.stl"))
        self.assertTrue(lp.labelled("text strip 6 copy 1.label-6"))
        for name in ("gridfinity-label-holder.stl", "coupon.label-", "label-A.stl", None):
            with self.subTest(name=name):
                self.assertFalse(lp.labelled(name))
        self.assertEqual(lp.test_words("bin.label-test.stl"), [])

    def test_file_names(self):
        self.assertEqual(lp.file_name("coupon-fit0.15.stl", "0.15"), "coupon-fit0.15.label-0.15.stl")
        self.assertEqual(lp.file_name("strip 6 copy 1: 6.0/9.4", "4.0/4.0"), "strip 6 copy 1- 6.0-9.4.label-4.0_4.0.stl")
        self.assertEqual(lp.file_name("part.STL"), "part.stl")
        self.assertEqual(lp.file_name("..."), "object.stl")
        self.assertEqual(lp.slug("$$$"), "label")

    def test_offsets_slide_away_from_the_middle(self):
        self.assertEqual(lp.offsets(2.5, 1.0), [0.0, 1.0, -1.0, 2.0, -2.0])
        self.assertEqual(lp.offsets(0.0, 1.0), [0.0])
        self.assertEqual(lp.offsets(-0.5, 1.0), [])


# ---------------------------------------------------------------------------------------------------------------
# The plate check
# ---------------------------------------------------------------------------------------------------------------
class Check(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.part = box(0, 0, 0, 10, 10, 2)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_a_coupon_plate_without_labels_fails(self):
        f = bambu_3mf(self.tmp / "lip-coupons.3mf", [("coupon-fit0.10.stl", self.part, (50, 50)),
                                                    ("coupon-fit0.15.stl", self.part, (80, 50))])
        r = run("check", f)
        self.assertEqual(r.returncode, 1)
        self.assertIn("a test plate (the file's name says coupons; its objects' names say coupon): 2 without a label",
                      r.stdout)
        self.assertIn("NO LABEL    coupon-fit0.10.stl", r.stdout)
        self.assertIn("a position on the bed is only a backup", r.stderr)

    def test_the_same_plate_with_every_copy_labelled_passes(self):
        f = bambu_3mf(self.tmp / "lip-coupons.3mf", [("coupon-fit0.10.label-0.10.stl", self.part, (50, 50)),
                                                    ("coupon-fit0.15.label-0.15.stl", self.part, (80, 50))])
        r = run("check", f)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("every piece labelled", r.stdout)
        self.assertIn("labelled    coupon-fit0.15.label-0.15.stl", r.stdout)

    def test_one_label_on_a_plate_makes_it_a_test_plate(self):
        f = bambu_3mf(self.tmp / "plate.3mf", [("bin A.label-A.stl", self.part, (50, 50)), ("bin B.stl", self.part, (80, 50))])
        r = run("check", f)
        self.assertEqual(r.returncode, 1)
        self.assertIn("some of its objects are labelled", r.stdout)
        self.assertIn("NO LABEL    bin B.stl", r.stdout)

    def test_a_lone_coupon_needs_its_label_too(self):
        f = bambu_3mf(self.tmp / "pinboard.3mf", [("pinboard-coupon.stl", self.part, (50, 50))])
        self.assertEqual(run("check", f).returncode, 1)

    def test_a_plate_of_real_parts_passes(self):
        f = bambu_3mf(self.tmp / "bins-x2.3mf", [("bin.stl", self.part, (50, 50)), ("bin.stl", self.part, (80, 50))])
        r = run("check", f)
        self.assertEqual(r.returncode, 0)
        self.assertIn("not a test plate (2 objects)", r.stdout)

    def test_each_plate_of_a_project_is_judged_on_its_own(self):
        f = bambu_3mf(self.tmp / "project.3mf",
                      [("cover.stl", self.part, (50, 50)), ("slot A.stl", self.part, (50, 50)),
                       ("slot B.stl", self.part, (80, 50))],
                      plates=[[0], [1, 2]], plate_names=["Cover", "Slot test"])
        report = lp.check_plates(f)
        self.assertEqual([p["test"] for p in report], [False, True])
        self.assertEqual(report[1]["why"], ["the plate's name says test"])
        self.assertEqual(report[1]["unlabelled"], ["slot A.stl", "slot B.stl"])
        r = run("check", f)
        self.assertEqual(r.returncode, 1)
        self.assertIn("plate 2 (Slot test)", r.stdout)

    def test_a_label_a_build_cut_itself_passes_by_its_name(self):
        # A build that debosses its own labels (a piece in several filaments) names its STLs with the marker; the
        # check trusts the name and never looks at the geometry.
        f = bambu_3mf(self.tmp / "text-strip-6.3mf", [("copy 1 margins.label-6.0.stl", self.part, (50, 50)),
                                                      ("copy 2 margins.label-9.4.stl", self.part, (80, 50))])
        r = run("check", f)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("a test plate (the file's name says strip", r.stdout)
        self.assertIn("labelled    copy 2 margins.label-9.4.stl", r.stdout)

    def test_a_lone_ordinary_part_reads_in_the_singular(self):
        f = bambu_3mf(self.tmp / "bin.3mf", [("bin.stl", self.part, (50, 50))])
        self.assertIn("not a test plate (1 object)\n", run("check", f).stdout)

    def test_a_finder_copy_of_a_plate_is_not_a_test_plate_by_its_name(self):
        for name in ("bins copy.3mf", "bins copy 2.3mf", "bins Copy.3MF"):
            f = bambu_3mf(self.tmp / name, [("bin.stl", self.part, (50, 50))])
            self.assertEqual(lp.check_plates(f)[0]["test"], False, name)
        f = bambu_3mf(self.tmp / "bins copy test.3mf", [("bin.stl", self.part, (50, 50))])
        self.assertEqual(lp.check_plates(f)[0]["why"], ["the file's name says copy, test"])

    def test_objects_a_plate_does_not_list_are_still_checked(self):
        # The command-line slicer can write a plate whose list of objects is empty: they all go on that plate.
        f = bambu_3mf(self.tmp / "golf-coupons.3mf", [("01-coupon-case-base.stl", self.part, (50, 50)),
                                                      ("03-tee-83.stl", self.part, (80, 50))], plates=[[]])
        report = lp.check_plates(f)
        self.assertEqual(len(report), 1)
        self.assertEqual(report[0]["unlabelled"], ["01-coupon-case-base.stl", "03-tee-83.stl"])
        self.assertEqual(run("check", f).returncode, 1)
        # With several plates, the ones no plate lists are a group of their own.
        f = bambu_3mf(self.tmp / "project.3mf", [("cover.stl", self.part, (50, 50)), ("slot A.stl", self.part, (80, 50)),
                                                 ("slot B.stl", self.part, (80, 80))],
                      plates=[[0], [1]], plate_names=["Cover", "Slot test"])
        report = lp.check_plates(f)
        self.assertEqual([(p["plate"], p["unlabelled"]) for p in report],
                         [("1", ["cover.stl"]), ("2", ["slot A.stl"]), ("?", ["slot B.stl"])])

    def test_a_3mf_without_plates_is_one_plate_of_its_build_items(self):
        f = plain_3mf(self.tmp / "strips.3mf", ["strip 6.0 mm", "strip 9.4 mm.label-9.4"])
        report = lp.check_plates(f)
        self.assertEqual(len(report), 1)
        self.assertEqual(report[0]["unlabelled"], ["strip 6.0 mm"])
        self.assertEqual(report[0]["labelled"], ["strip 9.4 mm.label-9.4"])

    def test_refuses_what_is_not_a_3mf(self):
        bad = self.tmp / "bad.3mf"
        bad.write_text("not a zip")
        r = run("check", bad)
        self.assertEqual(r.returncode, 1)
        self.assertIn("not a 3MF", r.stderr)
        with zipfile.ZipFile(self.tmp / "dtd.3mf", "w") as z:
            z.writestr("3D/3dmodel.model", HEAD.replace("<model", "<!DOCTYPE model [<!ENTITY x 'y'>]><model") + "</model>")
        r = run("check", self.tmp / "dtd.3mf")
        self.assertEqual(r.returncode, 1)
        self.assertIn("DOCTYPE", r.stderr)
        with zipfile.ZipFile(self.tmp / "empty.3mf", "w") as z:
            z.writestr("x", "")
        self.assertIn("has no 3D/3dmodel.model", run("check", self.tmp / "empty.3mf").stderr)


# ---------------------------------------------------------------------------------------------------------------
# The hook
# ---------------------------------------------------------------------------------------------------------------
class Hook(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        part = box(0, 0, 0, 10, 10, 2)
        self.bad = bambu_3mf(self.tmp / "text-strip.3mf", [("strip copy 1.stl", part, (50, 50)),
                                                           ("strip copy 2.label-2.stl", part, (80, 50))])
        self.good = bambu_3mf(self.tmp / "good-strip.3mf", [("strip copy 1.label-1.stl", part, (50, 50))])
        self.plain = bambu_3mf(self.tmp / "bin.3mf", [("bin.stl", part, (50, 50))])

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_asks_the_person_before_bambu_open_opens_an_unlabelled_test_plate(self):
        r, out = hook(event("mcp__plugin_workshop_bambu-studio__bambu_open", file=str(self.bad)))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(out["hookEventName"], "PreToolUse")
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("1 of its 2 pieces carry no printed label: strip copy 1.stl", out["permissionDecisionReason"])
        self.assertIn("Approve only to print it without labels", out["permissionDecisionReason"])
        self.assertIn("Only the person can approve", out["additionalContext"])
        self.assertIn("label_parts.py add", out["additionalContext"])

    def test_refuses_outright_where_claude_code_might_not_ask_anyone(self):
        for mode in ("bypassPermissions", "dontAsk"):
            with self.subTest(mode=mode):
                ev = dict(event("mcp__plugin_workshop_bambu-studio__bambu_open", file=str(self.bad)), permission_mode=mode)
                r, out = hook(ev)
                self.assertEqual(out["permissionDecision"], "deny")
                self.assertIn("Only the person can choose to print it unlabelled", out["permissionDecisionReason"])
                self.assertNotIn("additionalContext", out)

    def test_lets_labelled_and_ordinary_plates_through_silently(self):
        for f in (self.good, self.plain, self.tmp / "missing.3mf"):
            with self.subTest(f=f.name):
                r, out = hook(event("mcp__plugin_workshop_bambu-studio__bambu_open", file=str(f)))
                self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_checks_a_shell_command_that_opens_a_3mf(self):
        for cmd in (f'open -a "Bambu Studio" {self.bad}', f"npx bambu-studio-mcp open {self.bad}",
                    f"/usr/bin/open '{self.bad}'"):
            with self.subTest(cmd=cmd):
                r, out = hook(event("Bash", command=cmd))
                self.assertEqual(out["permissionDecision"], "ask")
        ev = dict(event("Bash", command="open text-strip.3mf"), cwd=str(self.tmp))  # a path relative to the shell's
        self.assertEqual(hook(ev)[1]["permissionDecision"], "ask")

    def test_lets_other_shell_commands_through(self):
        for cmd in (f"unzip -l {self.bad}", f"python3 -I label_parts.py check {self.bad}", f"open -R {self.bad}",
                    f"open {self.good}", "open .", "ls", 'open "unbalanced.3mf'):
            with self.subTest(cmd=cmd):
                r, out = hook(event("Bash", command=cmd))
                self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_ignores_other_tools(self):
        r, out = hook(event("mcp__plugin_workshop_bambu-studio__bambu_preview", pid=1))
        self.assertEqual(r.stdout, "")
        r, out = hook(event("Write", file_path=str(self.bad), content="x"))
        self.assertEqual(r.stdout, "")

    def test_fails_open_on_input_it_cannot_read(self):
        corrupt = self.tmp / "coupon.3mf"
        corrupt.write_text("not a zip")
        for ev in ("not json", json.dumps(event("mcp__plugin_workshop_bambu-studio__bambu_open", file=str(corrupt))),
                   json.dumps({"tool_name": "Bash", "tool_input": {"command": ["open", "x.3mf"]}}),
                   json.dumps([])):
            with self.subTest(ev=ev[:40]):
                r, out = hook(ev)
                self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.assertIn("not checked", hook("not json")[0].stderr)


# ---------------------------------------------------------------------------------------------------------------
# STL and 3MF reading, and what `add` refuses before it cuts
# ---------------------------------------------------------------------------------------------------------------
class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_binary_and_ascii_stl(self):
        f = write_stl(self.tmp / "box.stl", box(0, 0, 0, 10, 20, 3))
        self.assertFalse(f.read_bytes().startswith(b"solid"))
        self.assertAlmostEqual(stl_volume(f), 600.0, places=3)
        tris = lp.read_stl(f)
        ascii_stl = "solid x\n" + "".join(
            "facet normal 0 0 0\nouter loop\n" + "".join(f"vertex {p[0]} {p[1]} {p[2]}\n" for p in t) + "endloop\nendfacet\n"
            for t in tris) + "endsolid x\n"
        (self.tmp / "a.stl").write_text(ascii_stl)
        self.assertEqual(lp.read_stl(self.tmp / "a.stl"), [tuple(tuple(p) for p in t) for t in tris])
        (self.tmp / "bad.stl").write_text("hello")
        with self.assertRaisesRegex(lp.Refused, "not an STL"):
            lp.read_stl(self.tmp / "bad.stl")
        (self.tmp / "half.stl").write_text("solid x\nvertex 0 0 0\nendsolid\n")
        with self.assertRaisesRegex(lp.Refused, "whole triangles"):
            lp.read_stl(self.tmp / "half.stl")

    def test_refuses_files_too_big_to_read(self):
        f = write_stl(self.tmp / "box.stl", box(0, 0, 0, 10, 20, 3))
        g = plain_3mf(self.tmp / "p.3mf", ["a"])
        old, lp.MAX_ENTRY = lp.MAX_ENTRY, 100
        try:
            with self.assertRaisesRegex(lp.Refused, "over 1 GiB"):
                lp.read_stl(f)
            with self.assertRaisesRegex(lp.Refused, "unpacks to"):
                lp.check_plates(g)
        finally:
            lp.MAX_ENTRY = old

    def test_faces_up_finds_each_flat_top_highest_first(self):
        vs, tris = step_block()
        levels = lp.faces_up([tuple(vs[i] for i in t) for t in tris], 1.0)
        self.assertEqual([z for z, _ in levels], [8.0, 3.0])
        self.assertAlmostEqual(levels[0][1], 80.0)
        self.assertAlmostEqual(levels[1][1], 520.0)
        self.assertEqual([z for z, _ in lp.faces_up([tuple(vs[i] for i in t) for t in tris], 100.0)], [3.0])

    def test_reads_a_3mfs_objects_in_the_plates_frame(self):
        f = bambu_3mf(self.tmp / "p.3mf", [("strip copy 1.stl", box(0, 0, 0, 10, 20, 2), (100, 50)),
                                           ("strip copy 2.stl", box(0, 0, 0, 10, 20, 2), (120, 50))])
        jobs = lp.objects_to_write(f, ["copy 2=B"])
        self.assertEqual([(n, t) for n, _, t in jobs], [("strip copy 1.stl", None), ("strip copy 2.stl", "B")])
        lo, hi = lp.bounds(jobs[1][1])
        self.assertEqual((lo, hi), ([120.0, 50.0, 0.0], [130.0, 70.0, 2.0]))  # component z +1, item z -1

    def test_leaves_modifier_parts_out_and_refuses_a_piece_of_several_parts(self):
        f = bambu_3mf(self.tmp / "p.3mf", [("a.stl", box(0, 0, 0, 10, 10, 2), (0, 0))])
        with zipfile.ZipFile(f) as z:
            files = {n: z.read(n).decode() for n in z.namelist()}
        files["3D/3dmodel.model"] = files["3D/3dmodel.model"].replace(
            "</components>", '<component p:path="/3D/Objects/object_1.model" objectid="1" '
            'transform="1 0 0 0 1 0 0 0 1 0 0 5"/></components>', 1)
        files["3D/Objects/object_1.model"] = files["3D/Objects/object_1.model"].replace(
            "</resources>", f'<object id="9" type="model">{mesh_xml(*box(0, 0, 0, 1, 1, 1))}</object></resources>')
        files["3D/3dmodel.model"] = files["3D/3dmodel.model"].replace(
            "</components>", '<component p:path="/3D/Objects/object_1.model" objectid="9"/></components>', 1)
        files["Metadata/model_settings.config"] = files["Metadata/model_settings.config"].replace(
            "</object>", '<part id="9" subtype="modifier_part"/></object>')
        g = self.tmp / "q.3mf"
        with zipfile.ZipFile(g, "w") as z:
            for n, text in files.items():
                z.writestr(n, text)
        pkg = lp.Package(g)
        self.assertEqual(len(pkg.meshes(lp.MODEL, "2", lp.IDENTITY, "2")), 2)  # the modifier left out, two parts
        with self.assertRaisesRegex(lp.Refused, r"has 2 parts .* name its STL <name>\.label-<text>\.stl"):
            lp.objects_to_write(g, [])

    def test_names_an_object_by_its_name_or_a_unique_part_of_it(self):
        f = bambu_3mf(self.tmp / "p.3mf", [("strip.stl", box(0, 0, 0, 5, 5, 2), (0, 0)),
                                           ("strip.stl", box(0, 0, 0, 5, 5, 2), (10, 0))])
        self.assertEqual([n for n, _, _ in lp.objects_to_write(f, [])], ["strip.stl", "strip.stl 2"])
        self.assertEqual([t for _, _, t in lp.objects_to_write(f, ["strip=A", "strip.stl 2=B"])], ["A", "B"])
        with self.assertRaisesRegex(lp.Refused, "matches 2 objects"):
            lp.objects_to_write(f, ["str=A"])
        with self.assertRaisesRegex(lp.Refused, "NAME=TEXT"):
            lp.objects_to_write(f, ["strip"])

    def test_3mf_details(self):
        self.assertEqual(lp.matrix(""), lp.IDENTITY)
        with self.assertRaisesRegex(lp.Refused, "12"):
            lp.matrix("1 0 0")
        turn = (0, 1, 0, -1, 0, 0, 0, 0, 1, 5, 0, 0)  # a quarter turn about z, then +5 in x
        self.assertEqual(lp.apply(lp.compose(turn, lp.IDENTITY), (1, 0, 0)), (5, 1, 0))
        f = plain_3mf(self.tmp / "p.3mf", ["a"])
        with zipfile.ZipFile(f, "a") as z:
            z.writestr("3D/Objects/deep.model", HEAD + '<resources><object id="1"><components>'
                       '<component objectid="1"/></components></object></resources></model>')
        pkg = lp.Package(f)
        with self.assertRaisesRegex(lp.Refused, "nested"):
            pkg.meshes("3D/Objects/deep.model", "1", lp.IDENTITY, "1")
        with self.assertRaisesRegex(lp.Refused, "no object 7"):
            pkg.meshes(lp.MODEL, "7", lp.IDENTITY, "7")
        self.assertEqual(pkg.name("42"), "object 42")

    def test_refuses_a_mesh_that_names_a_vertex_it_has_not_got(self):
        f = self.tmp / "p.3mf"
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("3D/3dmodel.model", HEAD + '<resources><object id="1"><mesh><vertices><vertex x="0" y="0" z="0"/>'
                       '</vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh></object>'
                       '<object id="2"><mesh/></object></resources><build><item objectid="1"/></build></model>')
        pkg = lp.Package(f)
        with self.assertRaisesRegex(lp.Refused, "names a vertex"):
            pkg.meshes(lp.MODEL, "1", lp.IDENTITY, "1")
        with self.assertRaisesRegex(lp.Refused, "without vertices"):
            pkg.meshes(lp.MODEL, "2", lp.IDENTITY, "2")

    def test_add_refuses_before_cutting(self):
        stl = write_stl(self.tmp / "strip.stl", box(0, 0, 0, 60, 14, 1.2))
        three = bambu_3mf(self.tmp / "p.3mf", [("strip.stl", box(0, 0, 0, 60, 14, 1.2), (0, 0))])
        for args, says in [((stl,), "an STL takes --text"), ((stl, "--text", "A", "--object", "x=A"), "an STL takes"),
                           ((three,), "a 3MF takes --object"), ((three, "--text", "A"), "a 3MF takes"),
                           ((self.tmp / "part.obj", "--text", "A"), "an STL or a 3MF"),
                           ((stl, "--text", "5€"), "no letter for"),
                           ((self.tmp / "missing.stl", "--text", "A"), "FileNotFoundError")]:
            with self.subTest(args=args[1:]):
                r = run("add", *args)
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertIn(says, r.stderr)
        self.assertFalse((self.tmp / "labelled").exists())
        r = run("add", stl, "--text", "A", "--angle", "45")
        self.assertEqual(r.returncode, 2)  # argparse: 45 is not a choice

    @unittest.skipIf(importlib.util.find_spec("manifold3d"), "manifold3d is installed here")
    def test_add_says_how_to_get_manifold3d(self):
        stl = write_stl(self.tmp / "strip.stl", box(0, 0, 0, 60, 14, 1.2))
        r = run("add", stl, "--text", "A")
        self.assertEqual(r.returncode, 1)
        self.assertIn(f"uv run --no-project --with {lp.MANIFOLD} python -I", r.stderr)

    def test_a_label_already_there_is_never_cut_twice(self):
        with self.assertRaisesRegex(lp.Refused, "already carries a label"):
            lp.label_one([], "strip.label-A.stl", "B", None, None, None)

    def test_main_reports_unreadable_files_without_a_traceback(self):
        f = self.tmp / "x.stl"
        f.write_bytes(b"\xff" * 10)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(lp.main(["add", str(f), "--text", "A"]), 1)
        self.assertIn("not an STL", err.getvalue())


# ---------------------------------------------------------------------------------------------------------------
# The cut, through uv with the pinned manifold3d
# ---------------------------------------------------------------------------------------------------------------
UV = shutil.which("uv") or next((p for p in ("/opt/homebrew/bin/uv",) if Path(p).exists()), None)


def kernel_available():
    if not UV:
        return False
    r = subprocess.run([UV, "run", "--offline", "--no-project", "--with", lp.MANIFOLD, "python", "-I", "-c",
                        "import manifold3d"], capture_output=True, text=True, check=False, timeout=300)
    return r.returncode == 0


KERNEL = kernel_available()


def cut(*args):
    return subprocess.run([UV, "run", "--offline", "--no-project", "--with", lp.MANIFOLD, "python", "-I", str(SCRIPT),
                           "add", *map(str, args)], capture_output=True, text=True, check=False, timeout=300)


@unittest.skipUnless(KERNEL, f"uv with {lp.MANIFOLD} in its cache is not on this machine")
class Cut(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_slides_the_label_clear_of_a_hole_in_the_middle(self):
        # a 14 x 60 strip 1.2 thick, a 6 mm square magnet hole right where the label would go
        src = write_stl(self.tmp / "strip copy 1.stl", frame((100, 80, 114, 140), (104, 107, 110, 113), 0, 1.2))
        r = cut(src, "--text", "6.0")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = self.tmp / "labelled" / "strip copy 1.label-6.0.stl"
        self.assertTrue(out.is_file())
        self.assertIn("along y", r.stdout)
        self.assertIn("from the middle to clear a hole or an edge", r.stdout)
        self.assertTrue(out.read_bytes().startswith(b"label_parts.py: label '6.0'"))
        removed = stl_volume(src) - stl_volume(out)
        self.assertGreater(removed, 2.0)
        self.assertLess(removed, 12.0)
        floor = faces_at(out, 0.8)  # the groove's floor, 0.4 mm down
        self.assertTrue(floor)
        for t in floor:  # every bit of it 0.8 mm or more from the hole
            for x, y, _ in t:
                self.assertTrue(abs(y - 110) >= 3.8 - 1e-3 or abs(x - 107) >= 3.8 - 1e-3, (x, y))
                self.assertTrue(100.8 - 1e-3 <= x <= 113.2 + 1e-3 and 80.8 - 1e-3 <= y <= 139.2 + 1e-3, (x, y))

    def test_a_label_in_the_middle_when_nothing_is_in_the_way(self):
        src = write_stl(self.tmp / "coupon.stl", box(0, 0, 0, 30, 12, 2))
        r = cut(src, "--text", "A1", "--out", self.tmp / "o")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("along x", r.stdout)
        self.assertIn("in the middle", r.stdout)
        xs = [p[0] for t in faces_at(self.tmp / "o" / "coupon.label-A1.stl", 1.6) for p in t]
        self.assertAlmostEqual(min(xs) + max(xs), 30.0, places=1)

    def test_goes_down_to_the_face_below_when_the_top_is_too_narrow(self):
        src = write_stl(self.tmp / "step coupon.stl", step_block())
        r = cut(src, "--text", "0.15")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("on the face at z 3.0", r.stdout)
        out = self.tmp / "labelled" / "step coupon.label-0.15.stl"
        self.assertTrue(faces_at(out, 2.6))
        self.assertFalse(faces_at(out, 7.6))

    def test_follows_angle_and_top(self):
        src = write_stl(self.tmp / "strip.stl", frame((100, 80, 114, 140), (104, 107, 110, 113), 0, 1.2))
        r = cut(src, "--text", "6.0", "--angle", "0")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("along x", r.stdout)
        r = cut(src, "--text", "6.0", "--top", "0.6")
        self.assertEqual(r.returncode, 1)
        self.assertIn("too thin for a 0.4 mm label over a 0.4 mm floor", r.stderr)

    def test_refuses_when_no_place_fits_and_writes_nothing(self):
        src = write_stl(self.tmp / "thin strip.stl", box(0, 0, 0, 60, 4, 2))
        r = cut(src, "--text", "AB", "--size", "4")
        self.assertEqual(r.returncode, 1)
        self.assertIn("fits nowhere", r.stderr)
        self.assertIn("smaller than the 5.0 mm label", r.stderr)
        self.assertFalse((self.tmp / "labelled").exists())
        src = write_stl(self.tmp / "tiny.stl", box(0, 0, 0, 2, 2, 2))
        r = cut(src, "--text", "A")
        self.assertIn("no face up is as big as the label", r.stderr)

    def test_refuses_a_mesh_that_is_not_closed_or_is_inside_out(self):
        vs, tris = box(0, 0, 0, 30, 12, 2)
        for name, mesh, says in [("open.stl", (vs, tris[:-1]), "Not manifold"),
                                 ("inside-out.stl", (vs, [(a, c, b) for a, b, c in tris]), "inside out")]:
            with self.subTest(name=name):
                r = cut(write_stl(self.tmp / name, mesh), "--text", "A")
                self.assertEqual(r.returncode, 1)
                self.assertIn("not one closed solid", r.stderr)
                self.assertIn(says, r.stderr)

    def test_never_cuts_a_label_where_the_part_goes_on_above_it(self):
        # --top names a height inside the block: solid under the label everywhere, but never open above it
        r = cut(write_stl(self.tmp / "block.stl", box(0, 0, 0, 30, 12, 5)), "--text", "A", "--top", "3")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no place on the face at z 3.00 holds it clear of holes and edges", r.stderr)

    def test_labels_a_3mfs_objects_and_the_plate_made_from_them_passes(self):
        src = bambu_3mf(self.tmp / "text-strip.3mf",
                        [("strip copy 1.stl", box(0, 0, 0, 14, 60, 1.2), (60, 70)),
                         ("strip copy 2.stl", box(0, 0, 0, 14, 60, 1.2), (90, 70)),
                         ("spacer.stl", box(0, 0, 0, 5, 5, 1.2), (150, 70))])
        self.assertEqual(run("check", src).returncode, 1)
        r = cut(src, "--object", "copy 1=6.0", "--object", "copy 2=9.4")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Slice these STLs again with --arrange 0", r.stdout)
        out = self.tmp / "text-strip-labelled"
        names = sorted(p.name for p in out.iterdir())
        self.assertEqual(names, ["spacer.stl", "strip copy 1.label-6.0.stl", "strip copy 2.label-9.4.stl"])
        lo, hi = lp.bounds(lp.read_stl(out / "strip copy 2.label-9.4.stl"))
        self.assertEqual([round(v, 3) for v in lo + hi], [90, 70, 0, 104, 130, 1.2])
        # the project the slicer would export from these names each copy by its file: the check sees the labels
        again = bambu_3mf(self.tmp / "text-strip-2.3mf", [(n, box(0, 0, 0, 1, 1, 1), (0, 0)) for n in names[1:]])
        self.assertEqual(run("check", again).returncode, 0)


if __name__ == "__main__":
    unittest.main()
