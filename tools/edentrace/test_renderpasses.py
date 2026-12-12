import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def record(ns, code, value=0, tid=1):
    return struct.pack('<QIHHII', ns, tid, code, 2, value, 0)


def begin(ns, handle, tid=1, width=1024):
    return (record(ns, 21, handle, tid)
            + record(ns + 1, 23, width | (576 << 14) | (5 << 28), tid))


def report(data, *args):
    with tempfile.TemporaryDirectory() as directory:
        (Path(directory) / 'rp4-trace.bin').write_bytes(data)
        return subprocess.run([sys.executable, '-I', str(Path(__file__).with_name('renderpasses.py')),
                               directory, *args], capture_output=True, text=True)


class RenderpassTests(unittest.TestCase):
    def test_only_consecutive_matches_on_the_same_thread(self):
        data = b''.join([
            begin(1, 10), record(5, 13), begin(10, 10), begin(20, 10, tid=2),
            begin(30, 10), begin(40, 10, width=1280), begin(50, 10),
            record(60, 13), begin(70, 11), begin(80, 10), record(90, 13),
            begin(100, 10),
        ])
        result = report(data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('7 render passes over 2 guest frames', result.stdout)
        self.assertIn('(1024, 576, 5): 3.00, 0.50', result.stdout)
        self.assertIn('(1280, 576, 5): 0.50, 0.00', result.stdout)

    def test_only_attributes_the_immediately_preceding_end_on_that_thread(self):
        data = b''.join([
            record(1, 13), begin(2, 10), record(5, 22, 0),
            begin(6, 10, tid=2), record(8, 22, 1, tid=2), begin(9, 10),
            record(12, 22, 7), begin(13, 11), begin(16, 11),
            record(18, 22, 9), record(19, 21, 12), begin(20, 11), record(23, 13),
        ])
        result = report(data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('(1024, 576, 5): 6.00, 2.00', result.stdout)
        detail = result.stdout.split('Pass ends followed by')[1]
        self.assertIn('1.00  other (submit', detail)
        self.assertNotIn('framebuffer switch', detail)
        self.assertNotIn('0x', detail)

    def test_deferred_clear_is_a_reason_instead_of_a_return_address(self):
        data = record(2, 13) + begin(3, 10) + record(5, 22, 2) + begin(7, 10) + record(9, 13)
        result = report(data)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count('flush deferred clear'), 2)
        self.assertNotIn('0x2', result.stdout)

    def test_following_includes_new_framebuffers_and_keeps_threads_separate(self):
        data = b''.join([
            record(1, 13), begin(2, 10), record(5, 22, 7),
            begin(6, 99, tid=2, width=16), record(9, 22, 1, tid=2),
            begin(11, 11, width=8), begin(14, 100, tid=2, width=32),
            record(17, 13), record(20, 13),
        ])
        self.assertNotIn('Next pass by previous', report(data).stdout)
        result = report(data, '--following')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('0.50  0x7 -> (8, 576, 5)', result.stdout)
        self.assertIn('0.50  framebuffer switch -> (32, 576, 5)', result.stdout)
        self.assertNotIn('-> (16, 576, 5)', result.stdout)

    def test_following_drops_incomplete_begins_and_unmatched_areas(self):
        data = b''.join([
            record(1, 13), begin(2, 10), record(6, 22, 7),
            record(7, 21, 11), begin(8, 12), record(11, 22, 8),
            record(12, 21, 13), record(13, 22, 9), record(14, 23, 42),
            begin(15, 14, width=8), record(19, 13),
        ])
        result = report(data, '--following')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('1.00  0x9 -> (8, 576, 5)', result.stdout)
        self.assertNotIn('0x7 ->', result.stdout)
        self.assertNotIn('0x8 ->', result.stdout)

    def test_requires_a_frame_interval(self):
        result = report(record(2, 13) + begin(3, 10))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('complete guest intervals', result.stderr)


if __name__ == '__main__':
    unittest.main()
