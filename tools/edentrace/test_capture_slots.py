from pathlib import Path
import runpy
import unittest

reader = runpy.run_path(str(Path(__file__).with_name('capture_slots.py')))
analyze = reader['analyze']


def event(ms, kind, phase, arg=0, tid=7):
    return reader['EVENT'].pack(ms * 1_000_000, tid, kind, phase, arg, 0)


def frame(t, slot, tick=None):
    layer = event(t + 1, 15, 0, (2 << 16) | slot)
    if tick is not None:
        layer += event(t + 2, 11, 0, tick) + event(t + 7, 11, 1)
    return (event(t, 18, 0) + layer + event(t + 8, 15, 1) + event(t + 9, 18, 1)
            + event(t + 10, 15, 0, 4 << 16) + event(t + 11, 15, 1))


class CaptureSlots(unittest.TestCase):
    def test_prior_use_and_partial_edges(self):
        data = (event(0, 18, 1) + frame(1, 1, 18) + frame(21, 0)
                + event(37, 10, 0, 21, tid=8) + frame(41, 1, 21) + event(60, 18, 0))
        self.assertEqual(analyze(data), dict(slots=2, captures=3, total_wait_ms=21,
                         longest_wait_ms=7, over_5ms=3, semaphore_waits=2,
                         matched_prior_uses=1, median_prior_ready_to_submit_ms=28))

    def test_no_slow_wait(self):
        data = frame(1, 0) + frame(21, 1)
        self.assertIsNone(analyze(data)['median_prior_ready_to_submit_ms'])

    def test_reject_ambiguous_or_incomplete(self):
        start = frame(1, 0)
        submit = event(15, 10, 0, 4, tid=8)
        for data in (start[:-1], start + frame(21, 0), start + frame(21, 2),
                     start + submit + submit, start + frame(21, 1) + frame(41, 0, 72),
                     start + event(20, 18, 0, tid=18), start + event(20, 18, 0) + event(23, 18, 1)):
            with self.assertRaises(ValueError):
                analyze(data)


if __name__ == '__main__':
    unittest.main()
