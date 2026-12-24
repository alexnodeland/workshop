"""models/golf/plate.py, run for real on box STLs written here: where it puts parts on the X2D's 256 mm plate.

    python3 -I -m unittest discover -s tests

A plate that doesn't fill the bed must sit in its middle, as nearly square as its parts allow, every part its edge
from the bed's sides (and the auxiliary nozzle's reach) and its gap from the next: the golf coupons, packed into the
plate's front left corner, lifted there in ABS (2026-12-23).
"""

import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLATE = Path(__file__).resolve().parent.parent / "models" / "golf" / "plate.py"
BED = 256.0


def box_stl(path, w, h, t=5.0, x=30.0, y=40.0):
    """A w x h x t box as a binary STL, away from the origin so plate.py must move it."""
    vs = [(x + a * w, y + b * h, c * t) for c in (0, 1) for b in (0, 1) for a in (0, 1)]
    faces = [(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4),
             (2, 6, 7), (2, 7, 3), (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)]
    data = bytearray(80) + struct.pack("<I", len(faces))
    for f in faces:
        data += struct.pack("<12f", 0, 0, 0, *(c for i in f for c in vs[i])) + b"\0\0"
    Path(path).write_bytes(bytes(data))


class GolfPlate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        box_stl(self.tmp / "small.stl", 40, 20)
        box_stl(self.tmp / "long.stl", 90, 18)

    def lay(self, *parts, x_min=0.0, edge=7.0, gap=12.0):
        out = self.tmp / "out"
        run = subprocess.run([sys.executable, "-I", str(PLATE), str(out), "--x-min", str(x_min), "--edge", str(edge),
                              "--gap", str(gap), *[str(self.tmp / p) for p in parts]], check=False, capture_output=True,
                             text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads((out / "plate.json").read_text())["parts"]

    @staticmethod
    def extent(parts):
        return (min(p["x"][0] for p in parts), max(p["x"][1] for p in parts),
                min(p["y"][0] for p in parts), max(p["y"][1] for p in parts))

    def test_a_small_plate_sits_in_the_middle(self):
        for x_min in (0.0, 20.5):
            with self.subTest(x_min=x_min):
                x0, x1, y0, y1 = self.extent(self.lay("small.stl:3", "long.stl:2", x_min=x_min))
                self.assertAlmostEqual((x0 + x1) / 2, (x_min + 7 + BED - 7) / 2, places=1)
                self.assertAlmostEqual((y0 + y1) / 2, BED / 2, places=1)
                self.assertGreater(y0, 60, "pulled back from the plate's front")

    def test_rows_make_the_layout_nearly_square(self):
        parts = self.lay("small.stl:4")  # one row is 196 x 20; two rows of two, 92 x 52; four rows, 40 x 116
        self.assertEqual(len({p["x"][0] for p in parts}), 2)
        self.assertEqual(len({p["y"][0] for p in parts}), 2)

    def test_every_part_keeps_its_edge_and_its_gap(self):
        for x_min in (0.0, 20.5):
            with self.subTest(x_min=x_min):
                parts = self.lay("small.stl:16", "long.stl:6", x_min=x_min)  # most of the plate
                x0, x1, y0, y1 = self.extent(parts)
                self.assertGreaterEqual(x0, x_min + 7 - 1e-6)
                self.assertGreaterEqual(y0, 7 - 1e-6)
                self.assertLessEqual(x1, BED - 7 + 1e-6)
                self.assertLessEqual(y1, BED - 7 + 1e-6)
                for i, a in enumerate(parts):
                    for b in parts[i + 1:]:
                        apart = max(b["x"][0] - a["x"][1], a["x"][0] - b["x"][1],
                                    b["y"][0] - a["y"][1], a["y"][0] - b["y"][1])
                        self.assertGreaterEqual(apart, 12 - 0.02, (a["file"], b["file"]))

    def test_too_many_parts_fail_and_say_which(self):
        run = subprocess.run([sys.executable, "-I", str(PLATE), str(self.tmp / "out"), str(self.tmp / "long.stl:60")],
                             check=False, capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertIn("doesn't fit: long.stl", run.stderr)


if __name__ == "__main__":
    unittest.main()
