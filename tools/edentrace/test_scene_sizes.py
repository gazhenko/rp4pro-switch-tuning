from pathlib import Path
import runpy
import unittest

reader = runpy.run_path(str(Path(__file__).with_name('scene_sizes.py')))
analyze = reader['analyze']


def mark(t, kind=5, arg=0, tid=7):
    return reader['EVENT'].pack(t, tid, kind, 0 if kind == 5 else 2, arg, 0)


def area(t, w, h, n):
    return mark(t, 21) + mark(t+1, 23, w | h << 14 | n << 28)


class SceneSizes(unittest.TestCase):
    def test_unique_per_interval_and_partial_edges(self):
        data = (mark(1, 23) + mark(2) + area(3, 1024, 576, 5) + area(5, 1024, 576, 5)
                + area(7, 1280, 720, 1) + mark(9) + area(10, 1280, 720, 1)
                + mark(12) + area(13, 1024, 576, 6) + mark(15, 21))
        self.assertEqual(analyze(data), dict(composite_intervals=2, areas=[
            dict(width=1024, height=576, attachments=5, intervals=1),
            dict(width=1280, height=720, attachments=1, intervals=2)]))

    def test_small_targets_and_interleaved_events(self):
        data = (mark(1) + mark(2, 21) + mark(3, 13, tid=9)
                + mark(4, 23, 512 | 288 << 14 | 7 << 28)
                + area(5, 512, 288, 1) + mark(7))
        self.assertEqual(analyze(data)['areas'],
                         [dict(width=512, height=288, attachments=7, intervals=1)])

    def test_bad_markers_and_incomplete_trace(self):
        base = mark(2) + area(3, 1024, 576, 5)
        for end in [b'', mark(1), mark(5, tid=9), mark(5, 23) + mark(6),
                    mark(5, 21) + mark(6), mark(5, 25) + mark(6), mark(6)[:-1]]:
            with self.assertRaises(ValueError):
                analyze(base + end)


if __name__ == '__main__':
    unittest.main()
