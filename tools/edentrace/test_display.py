"""Offline tests for matching Eden queue calls to SurfaceFlinger."""
from pathlib import Path
import runpy
import unittest
import struct

display = runpy.run_path(str(Path(__file__).with_name('display.py')))
compare = display['compare']


class DisplayTest(unittest.TestCase):
    def setUp(self):
        self.calls = [(100 * i, 100 * i + 9) for i in range(1, 41)]
        self.rows = [f'{start + 2} {end + 101} {end - 2}' for start, end in self.calls]

    def read(self):
        return compare(self.calls, '\n'.join(self.rows), refresh_ns=100)

    def test_overlapping_history_and_pending_frames(self):
        self.rows.extend(self.rows[-12:])
        self.rows += ['0 0 0', '123 9223372036854775807 0', '100', '']
        result = self.read()
        self.assertEqual(result['matched'], 40)
        self.assertEqual(result['adjacent_intervals'], 39)
        self.assertEqual(result['by_refreshes']['1']['intervals'], 39)

    def test_duplicate_display_time_excludes_both_calls_and_neighbors(self):
        self.rows[9] = '1002 1210 1007'
        result = self.read()
        self.assertEqual(result['matched'], 38)
        self.assertEqual(result['adjacent_intervals'], 36)
        self.assertNotIn('2', result['by_refreshes'])

    def test_missing_call_or_foreign_entry_breaks_interval(self):
        del self.rows[5]
        self.rows.append('1722 1840 1724')
        result = self.read()
        self.assertEqual(result['matched'], 39)
        self.assertEqual(result['adjacent_intervals'], 36)

    def test_interval_counts_and_times(self):
        result = compare([(1, 500001), (15000001, 15200001), (43000001, 43500001)],
                         '100 30000000 111\n15000100 46661000 0\n43000005 79983000 0')
        twice = result['by_refreshes']['2']
        self.assertEqual(twice['intervals'], 1)
        self.assertEqual(twice['display_ms'], 33.322)
        self.assertEqual(twice['between_calls_ms'], 28)
        self.assertEqual(twice['call_ms'], .5)

    def test_rates_use_both_halves_of_same_window(self):
        data = b''.join(struct.pack('<QIHHII', t * 1_000_000, 1, 13, 2, 0, 0)
                        for t in (100, 600, 1100, 2100))
        raw = '1 10 10\n20 200000000 20\n40 1500000000 40\n90 3000000000 90'
        first, second = display['halves'](data, raw)
        self.assertEqual((first['guest_fps'], second['guest_fps']), (2, 1))
        self.assertEqual((first['display_fps'], second['display_fps']), (1, 1))
        with self.assertRaises(ValueError):
            display['halves'](data, '20 200000000 20')

    def test_ambiguous_requests_and_clock_mismatch(self):
        with self.assertRaises(ValueError):
            compare(self.calls, '5 19 0')
        with self.assertRaises(ValueError):
            compare([(10, 30), (29, 40)], '21 30 0\n32 40 0')
        self.rows.append('104 220 105')
        with self.assertRaises(ValueError):
            self.read()


if __name__ == '__main__':
    unittest.main()
