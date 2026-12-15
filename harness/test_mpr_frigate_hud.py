"""Exercise both HUDs and reject incomplete or misleading captures."""
from pathlib import Path
import runpy
import unittest

from PIL import Image

here = Path(__file__).resolve().parent
mode = runpy.run_path(str(here / "mpr_frigate_hud.py"))["mode"]
shots = here.parent / "shots"


class FrigateHud(unittest.TestCase):
    def test_previous_runs(self):
        for run in ("mpr-ng", "mpr-6i", "mpr6x-late-r1", "mpr6y-fs",
                    "mpr6z3-bar", "mpr-np37-6z4"):
            for suffix, expected in (("ball", "ball"), ("fp", "visor")):
                with self.subTest(run=run, view=expected):
                    with Image.open(shots / f"{run}-{suffix}.png") as image:
                        self.assertEqual(mode(image), expected)
        with Image.open(shots / "mpr-ng-9.png") as image:
            self.assertEqual(mode(image), "visor")

    def test_missing_or_ambiguous(self):
        for size in ((800, 449), (800, 450), (460, 258)):
            for color in ("black", "cyan", "white"):
                with self.subTest(size=size, color=color):
                    self.assertEqual(mode(Image.new("RGB", size, color)), "unknown")


if __name__ == "__main__":
    unittest.main()

