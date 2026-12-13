"""Synthetic frame and counter boundaries for the np90 and np91 uniform probe."""
from pathlib import Path
import runpy
import unittest

reader = runpy.run_path(str(Path(__file__).with_name('uniform_reuse.py')))
analyze = reader['analyze']
EVENT = reader['EVENT']


def frame(t, counters=None, mode=1, thread=5):
    counters = list(counters or [2, 300, 1, 200, 1])
    counters += [0] * (20 - len(counters))
    return (EVENT.pack(t, thread, 5, 0, 0, 0) +
            EVENT.pack(t + 1, thread, 150, 2, mode, 0) +
            b''.join(EVENT.pack(t + 2 + i, thread, 130 + i, 2, count, 0)
                     for i, count in enumerate(counters)))


class Counters(unittest.TestCase):
    def test_trim_both_ends(self):
        result = analyze(frame(10)[EVENT.size:] + frame(100) + frame(200) +
                         frame(300, [0] * 10 + [1, 4096, 1, 4096, 0]) +
                         frame(400)[:EVENT.size])
        self.assertEqual(result['totals'], dict(requests=3, bytes=4396, hits=2,
                                                bytes_reused=4296, changed=1))
        self.assertEqual(result['intervals'], 2)
        self.assertEqual(result['sizes']['1025-4096']['hits'], 1)

    def test_disabled(self):
        raw = b''.join(frame(t, [1, 64, 0, 0, 0], 0) for t in (100, 200, 300))
        self.assertEqual(analyze(raw)['mode'], 0)
        with self.assertRaises(ValueError):
            analyze(b''.join(frame(t, mode=0) for t in (100, 200, 300)))

    def test_size_banks(self):
        for mode in (2, 3, 7):
            data = b''.join(frame(t, [0] * 15 + [2, 131072, 1, 65536, 1], mode)
                            for t in (100, 200, 300))
            self.assertEqual(analyze(data)['totals']['bytes_reused'], 65536)
        with self.assertRaises(ValueError):
            analyze(b''.join(frame(t, mode=2) for t in (100, 200, 300)))

    def test_impossible_counts(self):
        for values in ([1, 256, 2, 256, 0], [2, 500, 1, 12, 1],
                       [1, 0, 1, 0, 0], [1, 100, 1, 20, 1],
                       [0] * 15 + [1, 4097, 1, 4097, 0]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                analyze(frame(100) + frame(200, values) + frame(300))

    def test_broken_sequence(self):
        for bad in (frame(200, mode=0), frame(200, thread=1), frame(200, mode=4),
                    frame(200)[:-EVENT.size], frame(200)[:EVENT.size] + frame(200)[2*EVENT.size:],
                    frame(200) + frame(200)[EVENT.size:], frame(100), frame(200)[:-1]):
            with self.assertRaises(ValueError):
                analyze(frame(100) + bad + frame(300))
        with self.assertRaises(ValueError):
            analyze(frame(100) + frame(200))


if __name__ == '__main__':
    unittest.main()
