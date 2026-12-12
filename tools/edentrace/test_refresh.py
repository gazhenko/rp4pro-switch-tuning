"""Exercise period estimates and scored-window validation."""
from pathlib import Path
import runpy
import unittest

measure = runpy.run_path(str(Path(__file__).with_name('refresh.py')))['measure']


class RefreshTest(unittest.TestCase):
    def setUp(self):
        self.period = 16_661_245
        times = [n * self.period for n in (4, 6, 9, 10, 12)]
        self.rows = [f'{t - 22_000_000} {t} 0' for t in times]
        self.score = dict(label='walk', frames=3, t0_ns=times[1],
                          frametimes_ms=[round(x*self.period/1e6, 3) for x in (3, 1, 2)])

    def test_period_tracks_early_and_late_intervals(self):
        result = measure(self.score, '\n'.join(self.rows + self.rows[1:]))
        self.assertEqual(result['refresh_ns'], self.period)
        self.assertEqual(result['drift_per_600_frames_ms'], 6.506)
        self.assertEqual(result['median_request_to_display_ms'], 22)
        self.assertEqual(result['by_refreshes'][3]['intervals'], 1)
        self.assertEqual(result['refresh_count'], 6)

    def test_reject_missing_or_conflicting_display_timestamps(self):
        for rows in (self.rows[:-1], self.rows[2:], self.rows + [f'9 {9*self.period} 0']):
            with self.assertRaises(ValueError):
                measure(self.score, '\n'.join(rows))

    def test_reject_different_window(self):
        self.score['frametimes_ms'][0] -= 0.01
        with self.assertRaises(ValueError):
            measure(self.score, '\n'.join(self.rows))


if __name__ == '__main__':
    unittest.main()
