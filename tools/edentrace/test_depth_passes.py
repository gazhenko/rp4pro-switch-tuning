from pathlib import Path
import runpy
import unittest

reader = runpy.run_path(str(Path(__file__).with_name('depth_passes.py')))
analyze = reader['analyze']


def mark(t, k=5, x=0, tid=3):
    return reader['EVENT'].pack(t, tid, k, 0 if k == 5 else 2, x, 0)


def square(t, handle, size=720, aspect=2):
    area = size | (size << 14) | (1 << 28)
    return mark(t, 21, handle) + mark(t+1, 23, area) + mark(t+2, 108, aspect)


class DepthPasses(unittest.TestCase):
    def test_depth_cut_and_reopen(self):
        raw = (mark(1, 22) + mark(2) + square(3, 42) + mark(6, 24, 43)
               + mark(7, 111, 515 | (1 << 30)) + mark(8, 22)
               + square(9, 42) + mark(12, 22) + mark(13) + mark(14, 21))
        r = analyze(raw, 0)
        self.assertEqual(r['depth_passes'], {720: 2})
        self.assertEqual(r['cuts_in_depth'], {720: 1})
        self.assertEqual(r['matching_depth_reopens'], 1)
        self.assertEqual(r['depth_clears'], 1)

    def test_complete_depth_pass_and_square_color(self):
        raw = (mark(1) + square(2, 9, 1024, 1) + mark(5, 111, 515) + mark(6, 22)
               + mark(7) + square(8, 12, 720, 6) + mark(11, 109, 515)
               + mark(12, 22) + mark(13, 110, 1035) + mark(14))
        r = analyze(raw, 1280)
        self.assertEqual(r['composite_intervals'], 2)
        self.assertEqual(r['depth_passes'], {720: 1})
        self.assertEqual(r['postponed'], 1)
        self.assertEqual(r['cuts_in_depth'], {})
        self.assertEqual(r['submits_after_depth'], 1)

    def test_missing_or_contradictory_markers(self):
        a = mark(1) + mark(2, 111, 515) + square(3, 4)
        for fragment in [mark(6, 111, 515), mark(6, 110, 777), mark(6, 108, 2),
                         mark(6, 111, 515 | (1 << 30)), mark(6, 22, tid=8),
                         mark(6, 25), mark(6, 21), mark(6, 22)[:-1]]:
            with self.assertRaises(ValueError):
                analyze(a + fragment + mark(7), 1280)
        with self.assertRaises(ValueError):
            analyze(a + mark(6, 109, 515) + mark(7), 0)
        with self.assertRaises(ValueError):
            analyze(a[:-reader['EVENT'].size] + mark(6, 22) + mark(7), 1280)


if __name__ == '__main__':
    unittest.main()
