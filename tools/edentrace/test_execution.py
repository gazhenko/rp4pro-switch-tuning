"""Run with python3 -I tools/edentrace/test_execution.py."""
from pathlib import Path
import runpy
import unittest

read = runpy.run_path(str(Path(__file__).with_name('execution.py')))['summarize']
MS = 1_000_000


class Execution(unittest.TestCase):
    def setUp(self):
        self.roles = [(7, 'CPUCore_1'), (8, 'CPUCore_2'), (9, 'CPUCore_0'), (5, 'private')]
        self.spans = [(10 * MS, 110 * MS)]
        self.rows = [(50 * MS, t, 177, 2, 100, 0) for t in (7, 8, 9)]
        self.rows += [(t * MS, 5, 178, 2, 0, 0) for t in range(0, 120, 10)]

    def test_clipping_and_half_open_bounds(self):
        self.rows += [(92 * MS, 8, 174, 2, 91000, 0), (115 * MS, 7, 174, 2, 9000, 0)]
        d = read(self.rows, self.roles, self.spans)
        gap, = d['gaps']
        self.assertEqual(gap['longest_run_ms'], [0, 4, 82])
        self.assertEqual(gap['ticks'], 10)
        self.assertNotIn('lock_samples', gap)
        self.assertNotIn('private', str(d))

    def test_groups_per_core(self):
        self.rows += [(15 * MS, 9, 183, 2, 999, 0),  # outside central 70%
                      (72 * MS, 7, 183, 2, 32000, 0), (81 * MS, 7, 183, 2, 64000, 0),
                      (74 * MS, 8, 179, 2, 0, 0), (75 * MS, 8, 180, 2, 0, 0),
                      (70 * MS, 8, 181, 2, 0, 0), (39 * MS, 9, 182, 2, 0x01020304, 0)]
        d = read(self.rows, self.roles, self.spans)
        gap, = d['gaps']
        self.assertEqual(gap['lock_samples'], [0, 64, 0])
        self.assertEqual(gap['sampled_lock_ns'], [None, 1500, None])
        self.assertEqual(gap['loads_k'], [0, 0, 2.048])
        self.assertEqual(gap['stores_k'], [0, 0, 2.048])
        self.assertEqual(gap['counter_reads_k'], [0, 0, 4.096])
        self.assertEqual(gap['svc_counts'][0], [4, 3, 2, 1])

    def test_no_guessing(self):
        for rows, roles in [(self.rows[:-12], self.roles), (self.rows, self.roles[1:]),
                            (self.rows + [(60 * MS, 4, 177, 2, 0, 0)],
                             self.roles + [(4, 'CPUCore_2')])]:
            with self.assertRaises(ValueError):
                read(rows, roles, self.spans)


if __name__ == '__main__':
    unittest.main()
