"""Check Mario Kart highlight counts against archived device captures."""
from pathlib import Path
import runpy
import unittest

from PIL import Image


here = Path(__file__).resolve().parent
measure = runpy.run_path(str(here / 'mk8d_highlights.py'))['measure']


class Highlights(unittest.TestCase):
    def test_intro(self):
        samples = [
            ('mk8d-np44-intro6', 1274, 1688, 2.128),
            ('mk8d-np45-intro6', 0, 0, 0.781),
            ('mk8d-stock-intro5', 437, 559, 2.2),
        ]
        for label, white, near, percent in samples:
            with self.subTest(label=label), Image.open(here.parent / 'shots' / (label + '.png')) as shot:
                self.assertEqual(measure(shot), dict(white_in_box=white, near_white_in_box=near,
                                                     near_white_scene_pct=percent))

    def test_other_geometry(self):
        class OtherSize:
            size = (1280, 720)
        with self.assertRaises(ValueError):
            measure(OtherSize())


if __name__ == '__main__':
    unittest.main()
