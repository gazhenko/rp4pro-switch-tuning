"""Offline checks for the Kakariko scenery comparison."""
from pathlib import Path
import runpy
import unittest

from PIL import Image

root = Path(__file__).resolve().parent
shots = root.parent / 'shots'
view = runpy.run_path(str(root / 'botw_kakariko_view.py'))
compare = view['compare']


class Scenery(unittest.TestCase):
    def setUp(self):
        self.image = Image.open(shots / 'botw-np94-shops-batch-a-r1-pre.png')
        self.addCleanup(self.image.close)

    def test_known_shift(self):
        for pixels in (-48, 0, 28):
            image = self.image.copy()
            image.paste(self.image.crop((0, 100, 800, 283)), (pixels, 100))
            with self.subTest(pixels=pixels):
                result = compare(self.image, image)
                self.assertAlmostEqual(result['shift_pct'], pixels * 100 / 800, delta=0.3)

    def test_real_turn_difference(self):
        with Image.open(shots / 'botw-np94-shops-single-a-r1-pre.png') as other:
            result = compare(self.image, other)
            self.assertGreaterEqual(result['matches'], 5)
            self.assertTrue(-13 < result['shift_pct'] < -9)

    def test_lacks_scenery(self):
        flat = self.image.copy()
        flat.paste('black', (0, 100, 800, 283))
        with self.assertRaises(ValueError):
            compare(self.image, flat)

    def test_both_ends_of_both_walks(self):
        result = view['walks'](shots / 'botw-np94-shops-batch-a', shots / 'botw-np94-shops-single-a')
        self.assertEqual(list(result), ['r1-pre', 'r1-end', 'r2-pre', 'r2-end'])
        for v in result.values():
            self.assertTrue(-14 < v['shift_pct'] < -9)

    def test_incomplete_walk(self):
        result = view['walks'](shots / 'botw-np81-shops-frame-b', shots / 'botw-np81-shops-frame-b')
        self.assertIn('error', result['r2-end'])
        self.assertEqual(result['r1-pre']['shift_pct'], 0)

    def test_dialogue(self):
        with Image.open(shots / 'botw-np81-shops-frame-b-r2-end.png') as dialogue:
            with self.assertRaises(ValueError):
                compare(self.image, dialogue)

    def test_different_view_with_same_hud(self):
        with Image.open(shots / 'botw-np74-village-warm-a-r1-pre.png') as gate:
            self.assertTrue(view['visible'](gate))
            with self.assertRaises(ValueError):
                compare(self.image, gate)

    def test_road_in_sun_and_shade(self):
        result = view['walks'](shots / 'botw-np95-shops-direct-fau-a',
                               shots / 'botw-np95-shops-control-fau-a')
        for checkpoint, estimate in result.items():
            with self.subTest(checkpoint=checkpoint):
                self.assertTrue(-12 < estimate['shift_pct'] < -5)


if __name__ == '__main__':
    unittest.main()
