"""Exercise queue overlap and pace-relative delays entirely offline."""
from pathlib import Path
import runpy
import unittest

reader = runpy.run_path(str(Path(__file__).with_name('submission_waits.py')))
analyze = reader['analyze']


def record(ms, kind, phase=2, us=0):
    return reader['EVENT'].pack(ms * 1_000_000, 2 if kind == 10 else 1, kind, phase, us, 0)


class SubmissionTest(unittest.TestCase):
    def test_clip_and_combine_submissions(self):
        data = (record(1, 10, 0) + record(3, 9, 0) + record(5, 10, 1)
                + record(6, 10, 0) + record(8, 10, 1) + record(9, 9, 1)
                + record(10, 10, 0) + record(11, 10, 1))
        report = analyze(data)
        self.assertEqual(report['present']['mean_ms'], 6)
        self.assertEqual(report['submit_overlap']['mean_ms'], 4)
        self.assertEqual(report['remainder']['mean_ms'], 2)
        self.assertNotIn('target_to_return', report)

    def test_count_wait_before_present_if_late(self):
        data = (record(1, 60, us=8000) + record(5, 10, 0) + record(7, 61)
                + record(15, 10, 1) + record(15, 62) + record(15, 9, 0)
                + record(16, 9, 1))
        report = analyze(data)
        self.assertEqual(report['target_to_return']['mean_ms'], 7)
        self.assertEqual(report['overlap_after_target']['mean_ms'], 6)
        self.assertEqual(report['lock_wait']['mean_ms'], 8)
        self.assertEqual(report['held_before_target']['mean_ms'], 0)
        self.assertEqual(report['submit_overlap']['mean_ms'], 0)
        self.assertEqual(report['active_submit_age_for_late_returns']['mean_ms'], 4)

    def test_submit_age_requires_active_span_and_late_return(self):
        data = (record(1, 60, us=4000) + record(2, 10, 0) + record(5, 10, 1)
                + record(5, 9, 0) + record(6, 10, 0) + record(10, 10, 1)
                + record(11, 9, 1) + record(12, 60, us=2000) + record(13, 10, 0)
                + record(14, 9, 0) + record(16, 10, 1) + record(17, 9, 1))
        report = analyze(data)
        self.assertEqual(report['target_to_return']['over_3ms'], 1)
        self.assertIsNone(report['active_submit_age_for_late_returns'])

    def test_idle_queue_and_missing_events(self):
        data = (record(1, 10, 0) + record(2, 10, 1) + record(3, 60, us=6000)
                + record(7, 61) + record(7, 62) + record(9, 9, 0) + record(10, 9, 1))
        report = analyze(data)
        self.assertEqual(report['held_before_target']['max_ms'], 2)
        self.assertEqual(report['target_to_return']['mean_ms'], 1)
        with self.assertRaises(ValueError):
            analyze(data.replace(record(7, 62), b''))
        with self.assertRaises(ValueError):
            analyze(record(4, 9, 0) + record(5, 9, 1))

    def test_reject_overlapping_submissions(self):
        data = (record(1, 10, 0) + record(4, 10, 1) + record(3, 10, 0)
                + record(5, 10, 1) + record(6, 9, 0) + record(7, 9, 1))
        with self.assertRaises(ValueError):
            analyze(data)


if __name__ == '__main__':
    unittest.main()
