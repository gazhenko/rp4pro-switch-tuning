"""The tiler fit recovers known costs and leaves idle samples out."""
from pathlib import Path
import runpy
import unittest

tool = runpy.run_path(str(Path(__file__).with_name('tiler_fit.py')))
decode = tool['decode']


def record(triangles, jobs, tiler):
    blocks = [[0] * 64 for _ in range(2)]
    blocks[0][decode['FE']['JS1_JOBS']] = jobs
    blocks[0][decode['FE']['JS1_ACTIVE']] = tiler * 2
    blocks[0][decode['FE']['GPU_ACTIVE']] = tiler * 3
    blocks[1][decode['TILER']['TRIANGLES']] = triangles
    blocks[1][decode['TILER']['TILER_ACTIVE']] = tiler
    return 0, blocks


class TilerFit(unittest.TestCase):
    def test_recovers_costs(self):
        shapes = [(400_000, 900), (900_000, 5_000), (150_000, 4_000), (700_000, 300)]
        recs = [record(t, j, 4 * t + 2_000 * j) for t, j in shapes]
        a, b, r2 = tool['fit'](tool['samples'](recs))
        self.assertAlmostEqual(a, 4.0, places=6)
        self.assertAlmostEqual(b, 2_000.0, places=3)
        self.assertAlmostEqual(r2, 1.0, places=9)

    def test_idle_samples_are_left_out(self):
        recs = [record(500_000, 1_000, 5_000_000), record(10, 1, 400),
                record(500_000, 0, 5_000_000), record(900, 50, 2_000_000)]
        self.assertEqual(len(tool['samples'](recs)), 1)

    def test_proportional_columns_are_refused(self):
        recs = [record(1_000 * n, n, 5_000 * n) for n in (400, 800, 1_600)]
        with self.assertRaises(ValueError):
            tool['fit'](tool['samples'](recs))

    def test_ratios(self):
        r = tool['ratios'](tool['samples']([record(500_000, 1_000, 4_000_000),
                                              record(300_000, 1_000, 4_000_000)]))
        self.assertEqual(r['samples'], 2)
        self.assertAlmostEqual(r['per_triangle'], 10.0)
        self.assertAlmostEqual(r['per_job'], 4_000.0)
        self.assertAlmostEqual(r['triangles_per_job'], 400.0)
        self.assertAlmostEqual(r['tiler_share_of_slot1'], 0.5)

    def test_group_selection(self):
        pick = tool['selects']
        self.assertTrue(pick([], 'anything.bin'))
        self.assertTrue(pick(['la-'], 'la-stock-walk.bin'))
        self.assertFalse(pick(['la-'], 'botw-a.bin'))
        self.assertFalse(pick(['la-', '!stock'], 'la-stock-walk.bin'))
        self.assertTrue(pick(['la-', '!stock'], 'la-village-4t.bin'))
        self.assertTrue(pick(['!stock'], 'botw-a.bin'))
        self.assertFalse(pick(['!stock'], 'prof-sm3dw-stock.bin'))


if __name__ == '__main__':
    unittest.main()
