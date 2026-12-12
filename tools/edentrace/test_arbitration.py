import importlib.util
from pathlib import Path
import unittest


spec = importlib.util.spec_from_file_location('arbitration', Path(__file__).with_name('arbitration.py'))
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


def event(us, code, phase=2, address=9, tid=1):
    return a.RECORD.pack(us * 1000, tid, code, phase, address, 0)


class ArbitrationTests(unittest.TestCase):
    def test_counts_in_complete_guest_intervals_only(self):
        records = [
            event(0, a.REQUEST, 0), event(1, a.QUEUE), event(2, a.REQUEST, 0),
            event(3, a.QUEUED), event(5, a.RELEASED, tid=2), event(6, a.HANDOFF),
            event(12, a.REQUEST, 1, tid=3), event(16668, a.QUEUE),
            event(16669, a.REQUEST, 0), event(16678, a.RELEASED, tid=2),
            event(16679, a.NOTICED), event(33335, a.QUEUE),
            event(33335, a.REQUEST, 0),
        ]
        row = a.summarize(b''.join(reversed(records)))
        self.assertEqual(row['intervals'], 2)
        self.assertEqual(row['guest_fps'], 60)
        self.assertEqual(row['requests_per_frame'], 1)
        self.assertEqual(row['queued_per_frame'], .5)
        self.assertEqual(row['releases'], 2)
        self.assertEqual(row['handoffs'], 1)
        self.assertEqual(row['observed_during_delay'], 1)
        self.assertEqual(row['next_release_within_us_pct']['5'], 50)
        self.assertEqual(row['next_release_within_us_pct']['10'], 100)

    def test_only_later_releases_at_the_same_address_count(self):
        row = a.summarize(b''.join([
            event(0, a.QUEUE), event(1, a.RELEASED), event(2, a.REQUEST, 0),
            event(3, a.RELEASED, address=8), event(4, a.REQUEST, 0, address=8),
            event(5, a.RELEASED, address=8), event(16666, a.QUEUE),
        ]))
        self.assertEqual(row['addresses'], 2)
        self.assertEqual(row['busiest_address_pct'], 50)
        self.assertEqual(row['next_release_within_us_pct']['40'], 50)

    def test_incomplete_or_empty_sample_rejected(self):
        for data in (b'x', event(0, a.QUEUE), event(0, a.QUEUE) + event(4, a.QUEUE)):
            with self.assertRaises(ValueError):
                a.summarize(data)


if __name__ == '__main__':
    unittest.main()
