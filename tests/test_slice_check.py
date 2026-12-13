"""models/exhaust/slice_check.py, run for real on synthetic sliced projects.

    python3 -I -m unittest discover -s tests

No Bambu Studio needed: each project is a zip with a model file and a plate's G-code, as the command-line slicer
exports one. The part is two ribs standing on the bed and a floor laid across their tops, the shape the window
vent's floors had when they strung twice: the check passed a 23.5 mm bridge from rib to rib both times.
"""

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "models" / "exhaust" / "slice_check.py"
MODEL = ('<model><resources><object id="2"><components>'
         '<component objectid="1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object></resources>'
         '<build><item objectid="2" transform="1 0 0 0 1 0 0 0 1 100 100 0"/></build></model>')
LONG, RIB_LAYERS = 60.0, 5


def line(x0, y0, x1, y1, pieces=1):
    """A travel to the start, then the line, extruded in so many moves."""
    out = ["G1 X%.3f Y%.3f" % (x0 + 100, y0 + 100)]
    for i in range(1, pieces + 1):
        out.append("G1 X%.3f Y%.3f E.05" % (x0 + (x1 - x0) * i / pieces + 100, y0 + (y1 - y0) * i / pieces + 100))
    return out


def gcode(gap, floor):
    """Two ribs gap apart, RIB_LAYERS tall, then one layer of floor: a list of (feature, lines)."""
    g = []
    for k in range(RIB_LAYERS):
        g += ["; Z_HEIGHT: %.2f" % (0.2 + 0.24 * k), "; FEATURE: Outer wall"]
        for x in (0.0, gap):
            g += line(x, 0, x, LONG)
    g.append("; Z_HEIGHT: %.2f" % (0.2 + 0.24 * RIB_LAYERS))
    for feature, lines in floor:
        g.append("; FEATURE: " + feature)
        g += lines
    return "\n".join(g) + "\n"


def bridges(gap, pieces=1):
    """The floor as the slicer bridges it: lines from rib to rib, 0.4 apart."""
    return [m for k in range(int(LONG / 0.4)) for m in line(0, 0.4 * k, gap, 0.4 * k, pieces)]


def check(gap, floor):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "slice").mkdir()
        with zipfile.ZipFile(d / "slice" / "part.3mf", "w") as z:
            z.writestr("3D/3dmodel.model", MODEL)
            z.writestr("Metadata/plate_1.gcode", gcode(gap, floor))
        (d / "report.json").write_text(json.dumps({"parts": {"part": {"slicer": {"footprint": [0, gap, 0, LONG]}}}}))
        return subprocess.run([sys.executable, "-I", str(CHECK), d / "report.json", "part", d / "slice"],
                              capture_output=True, text=True, check=False, timeout=120)


class OverAir(unittest.TestCase):
    def test_a_short_bridge_passes(self):
        r = check(5.9, [("Bridge", bridges(5.9))])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS slice: nothing is laid over air", r.stdout)
        self.assertIn("0 over 8 mm", r.stdout)

    def test_a_bridge_from_rib_to_rib_fails(self):
        """The floors that strung: 23.5 mm, straight across nothing, in the direction the old check asked for."""
        r = check(23.5, [("Bridge", bridges(23.5))])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL slice: nothing is laid over air", r.stdout)
        self.assertRegex(r.stdout, r"Bridge, 2[23]\.\d mm")   # 23.5 between the ribs' centres

    def test_the_limit_is_the_standard(self):
        """STANDARDS.md: nothing flat wider than 8 mm prints over air."""
        self.assertEqual(check(7.5, [("Bridge", bridges(7.5))]).returncode, 0)
        self.assertEqual(check(9.0, [("Bridge", bridges(9.0))]).returncode, 1)

    def test_a_bridge_cut_into_short_moves_fails(self):
        """A run is measured along the path, however many moves the slicer cut it into."""
        r = check(23.5, [("Bridge", bridges(23.5, pieces=12))])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"Bridge, 2[23]\.\d mm")   # 23.5 between the ribs' centres

    def test_a_wall_loop_along_the_channel_fails(self):
        """Short bridges, and one wall laid along the middle of the channel with nothing under it: the keel's loops."""
        r = check(5.9, [("Bridge", bridges(5.9)), ("Inner wall", line(2.95, 0.2, 2.95, LONG - 0.2))])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("1 Inner wall", r.stdout)

    def test_no_place_and_no_feature_is_let_off(self):
        for feature in ("Bridge", "Overhang wall", "Outer wall", "Internal solid infill", "Support"):
            with self.subTest(feature=feature):
                self.assertEqual(check(23.5, [(feature, bridges(23.5))]).returncode, 1)

    def test_plastic_laid_in_an_arc_fails(self):
        """It reads straight moves only, so an arc that extrudes is a failure, not a blind spot."""
        arc = ["G1 X100 Y100", "G3 X123.5 Y100 I11.75 J0 E.9"]
        r = check(23.5, [("Bridge", arc)])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL slice (production): no plastic is laid in arcs", r.stdout)

    def test_a_first_layer_off_the_footprint_fails(self):
        """Nothing is trusted until the G-code is seen to land on the part: a wrong frame would read as all clear."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "slice").mkdir()
            with zipfile.ZipFile(d / "slice" / "part.3mf", "w") as z:
                z.writestr("3D/3dmodel.model", MODEL)
                z.writestr("Metadata/plate_1.gcode", gcode(5.9, [("Bridge", bridges(5.9))]))
            (d / "report.json").write_text(json.dumps({"parts": {"part": {"slicer": {"footprint": [40, 46, 0, LONG]}}}}))
            r = subprocess.run([sys.executable, "-I", str(CHECK), d / "report.json", "part", d / "slice"],
                               capture_output=True, text=True, check=False, timeout=120)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL slice (production): its first layer lands on the part's footprint", r.stdout)


if __name__ == "__main__":
    unittest.main()
