from pathlib import Path
import runpy
import unittest

reader = runpy.run_path(str(Path(__file__).with_name('worker_chunks.py')))
analyze = reader['analyze']


def mark(t, kind, value=0, thread=2):
    return reader['EVENT'].pack(t, thread, kind, 2, value, 0)


def group(t, sent, combined, busy, peak):
    return b''.join(mark(t+i, 104+i, value)
                    for i, value in enumerate((sent, combined, busy, peak)))


class WorkerChunks(unittest.TestCase):
    def test_partial_edges_and_complete_submissions(self):
        raw = (mark(1, 107) + group(2, 14, 3, 12, 4) + mark(9, 13) + group(10, 9, 2, 0, 0)
               + mark(20, 13) + group(21, 6, 3, 5, 12) + mark(26, 13) + mark(28, 104))
        self.assertEqual(analyze(raw), dict(guest_intervals=2, groups=2, sent=15,
                         combined=5, sent_to_busy_queue=5, max_queued=12, p95_queued=12))

    def test_interleaved_queue_event(self):
        a = group(1, 8, 4, 1, 1)
        mid = reader['EVENT'].size * 2
        raw = a[:mid] + mark(3, 13, thread=7) + a[mid:] + group(7, 2, 0, 1, 1) + mark(19, 13)
        self.assertEqual(analyze(raw)['sent'], 2)

    def test_invalid_counters_and_missing_end(self):
        for bad in [group(5, 3, 0, 4, 1), group(5, 3, 0, 1, 0), group(5, 0, 0, 0, 0),
                    mark(4, 104)+mark(5, 106), mark(4, 104)+mark(5, 105, thread=4),
                    group(5, 1, 1, 1, 1)[:-1]]:
            with self.assertRaises(ValueError):
                analyze(mark(2, 13)+bad+mark(21, 13))


if __name__ == '__main__':
    unittest.main()
