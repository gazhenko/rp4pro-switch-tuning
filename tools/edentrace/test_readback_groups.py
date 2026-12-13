from pathlib import Path
import runpy
import unittest

reader = runpy.run_path(str(Path(__file__).with_name('readback_groups.py')))
analyze = reader['analyze']


def mark(t, k=5, x=0, tid=3):
    return reader['EVENT'].pack(t, tid, k, 0 if k == 5 else 2, x, 0)


class ReadbackGroups(unittest.TestCase):
    def test_groups_only_in_complete_intervals(self):
        raw = (mark(1, 120, 128) + mark(2) + mark(3, 118, 7) + mark(4, 22)
               + mark(5, 119, 7) + mark(6, 120, 512) + mark(7) + mark(8, 118, 4)
               + mark(9, 118, 2) + mark(10, 119, 2) + mark(11, 120, 128)
               + mark(12) + mark(13, 118, 4))
        self.assertEqual(analyze(raw), dict(composite_intervals=2, candidates={7: 1, 4: 1, 2: 1},
                         grouped={7: 1, 2: 1}, images=9, aligned_bytes=640, barrier_calls_avoided=14))

    def test_control(self):
        r = analyze(mark(1) + mark(2, 118, 3) + mark(3))
        self.assertEqual(r['candidates'], {3: 1})
        self.assertEqual(r['barrier_calls_avoided'], 0)

    def test_np88_repeated_and_rejected(self):
        raw = (mark(1) + mark(2, 118, 3) + mark(3, 127, 2) + mark(4, 119, 3)
               + mark(5, 120, 192) + mark(6, 118, 2) + mark(7, 121, 4) + mark(8))
        r = analyze(raw)
        self.assertEqual(r['checks'], {127: {2: 1}, 121: {4: 1}})
        self.assertEqual(r['barrier_calls_avoided'], 4)
        for b in [mark(3, 127, 3), mark(3, 121, 6), mark(3, 123, 42),
                  mark(3, 121, 3) + mark(4, 121, 4)]:
            with self.assertRaises(ValueError):
                analyze(mark(1) + mark(2, 118, 3) + b + mark(5))

    def test_invalid_groups(self):
        head = mark(1) + mark(2, 118, 7)
        group = mark(3, 119, 7)
        for bad in [mark(3, 119, 8), mark(3, 120, 512), group, mark(3, 118, 1),
                    group + mark(4, 120, 65), group + mark(4, 120, 128),
                    mark(3) + group + mark(4, 120, 512), group + mark(4, 120, 512, 9),
                    group + mark(4, 118, 8), group[:-1]]:
            with self.assertRaises(ValueError):
                analyze(head + bad + mark(6))


if __name__ == '__main__':
    unittest.main()
