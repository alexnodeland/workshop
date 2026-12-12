"""prep_scan.py: its arguments, refusals and geometry without Blender; and, where Blender is installed, a real run on an
open dome with a floating speck, made here: no network, no download."""

import contextlib
import importlib.util
import io
import json
import math
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "plugins" / "workshop" / "scripts" / "prep_scan.py"
BLENDER = shutil.which("blender") or next(
    (p for p in ("/Applications/Blender.app/Contents/MacOS/Blender",) if Path(p).exists()), None)


def load():
    spec = importlib.util.spec_from_file_location("prep_scan", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Arguments(unittest.TestCase):
    def setUp(self):
        self.ps = load()

    def parse_fails(self, argv):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.ps.parse(argv)

    def test_arguments(self):
        a = self.ps.parse(["bust.glb", "--height", "150", "--rotate", "90,0,0", "--cut", "2", "--triangles", "300000"])
        self.assertEqual((a.height, a.scale, a.rotate, a.cut, a.triangles), (150, None, (90, 0, 0), 2, 300000))
        self.assertEqual(self.ps.parse(["scan.PLY", "--scale", "1000"]).scale, 1000)
        self.assertEqual(self.ps.parse(["scan.obj", "--height", "80"]).bed, (256, 256, 261))

    def test_refusals(self):
        self.parse_fails(["bust.glb"])  # a size is required
        self.parse_fails(["bust.glb", "--height", "100", "--scale", "1000"])  # not both
        self.parse_fails(["bust.fbx", "--height", "100"])  # not a format it reads
        self.parse_fails(["bust.glb", "--height", "-5"])
        self.parse_fails(["bust.glb", "--height", "100", "--rotate", "90,0"])
        self.parse_fails(["bust.glb", "--height", "100", "--cut", "-1"])
        self.parse_fails(["bust.glb", "--height", "100", "--min-part", "1.5"])

    def test_never_writes_into_a_git_repository(self):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "repo" / ".git").mkdir(parents=True)
        with self.assertRaises(SystemExit) as e:
            self.ps.outputs(self.ps.parse([str(tmp / "a.glb"), "--height", "9", "--out", str(tmp / "repo" / "a.stl")]))
        self.assertIn("inside the git repository", str(e.exception))
        stl, report = self.ps.outputs(self.ps.parse([str(tmp / "a.glb"), "--height", "9"]))
        self.assertEqual((stl.name, report.name, stl.parent), ("a-print.stl", "a-print.json", tmp.resolve()))


class Geometry(unittest.TestCase):
    def setUp(self):
        self.ps = load()

    def test_scale_and_decimate(self):
        a = self.ps.parse(["s.glb", "--height", "150"])
        self.assertAlmostEqual(self.ps.scale_factor(a, 0.5), 300)  # a half-metre bust, in metres
        self.assertEqual(self.ps.scale_factor(self.ps.parse(["s.glb", "--scale", "25.4"]), 7), 25.4)
        with self.assertRaises(SystemExit):
            self.ps.scale_factor(a, 0)
        self.assertEqual(self.ps.decimate_ratio(1000, 400_000), 1.0)
        self.assertAlmostEqual(self.ps.decimate_ratio(2_000_000, 400_000), 0.2)
        self.assertEqual(self.ps.default_voxel((40, 30, 60)), 0.15)
        self.assertAlmostEqual(self.ps.default_voxel((100, 120, 240)), 0.3)

    def test_hull_and_inside(self):
        square = [(0, 0), (10, 0), (10, 10), (0, 10), (5, 5), (3, 7)]
        h = self.ps.hull(square)
        self.assertEqual(sorted(h), [(0, 0), (0, 10), (10, 0), (10, 10)])
        self.assertTrue(self.ps.inside((5, 5), h))
        self.assertTrue(self.ps.inside((10, 5), h))  # on an edge
        self.assertFalse(self.ps.inside((11, 5), h))
        self.assertFalse(self.ps.inside((0, 0), [(0, 0), (1, 1)]))

    def test_solid_centroid_of_a_cube(self):
        # a 2 mm cube from (1,1,1) to (3,3,3), outward-facing triangles
        v = [(x, y, z) for x in (1, 3) for y in (1, 3) for z in (1, 3)]
        quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        tris = [t for a, b, c, d in quads for t in ((v[a], v[b], v[c]), (v[a], v[c], v[d]))]
        vol, com = self.ps.solid_centroid(tris)
        self.assertAlmostEqual(abs(vol), 8)
        for c in com:
            self.assertAlmostEqual(c, 2)
        self.assertEqual(self.ps.solid_centroid([]), (0.0, (0.0, 0.0, 0.0)))

    def test_fits(self):
        self.assertTrue(self.ps.fits([200, 100, 261], (256, 256, 261)))
        self.assertFalse(self.ps.fits([257, 100, 50], (256, 256, 261)))


MAKE_DOME = """
import bpy, sys
out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.1, segments=48, ring_count=24)
ob = bpy.context.object
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT")
for v in ob.data.vertices:
    v.select = v.co.z < -1e-6
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.delete(type="VERT"); bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.mesh.primitive_ico_sphere_add(radius=0.001, location=(0.15, 0, 0.05))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.wm.obj_export(filepath=out, export_selected_objects=True, export_materials=False)
"""


@unittest.skipUnless(BLENDER, "Blender is not installed")
class InBlender(unittest.TestCase):
    """An open hemisphere in metres, with a speck beside it: it comes out closed, flat on the bed and standing."""

    def test_an_open_dome_becomes_a_closed_solid(self):
        tmp = Path(tempfile.mkdtemp())
        make = tmp / "make.py"
        make.write_text(MAKE_DOME)
        dome = tmp / "dome.obj"
        run = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P"]
        subprocess.run([*run, str(make), "--", str(dome)], check=True, capture_output=True, timeout=300)
        r = subprocess.run([*run, str(SCRIPT), "--", str(dome), "--height", "60", "--cut", "3"],
                           check=False, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        report = json.loads((tmp / "dome-print.json").read_text())
        self.assertTrue(report["closed"])
        self.assertTrue(report["stands"])
        self.assertTrue(report["fits_bed"])
        self.assertEqual(report["size_mm"][2], 57.0)  # 60 mm tall, 3 mm cut off
        self.assertIn("dropped", " ".join(report["steps"]))
        # a 60 mm hemisphere less its bottom 3 mm: about pi/3 h^2 (3r - h) taken from the top, within 3 %
        r_mm, h = 60.0, 57.0
        cap = math.pi / 3 * h * h * (3 * r_mm - h) / 1000
        self.assertAlmostEqual(report["volume_cm3"] / cap, 1, delta=0.03, msg=report)
        self.assertTrue((tmp / "dome-print.stl").stat().st_size > 84)


if __name__ == "__main__":
    unittest.main()
