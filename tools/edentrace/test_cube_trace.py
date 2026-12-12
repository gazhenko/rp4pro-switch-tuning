"""Check the trace reader against a split frame and incomplete recordings."""
import runpy
import struct
import unittest
from pathlib import Path

count = runpy.run_path(str(Path(__file__).with_name("cube_trace.py")))["count"]


def event(t, k, a=0, ph=2):
    return struct.pack('<QIHHII', t, 3, k, ph, a, 0)


class CopyTrace(unittest.TestCase):
    def test_uses_complete_guest_intervals(self):
        data = b''.join([
            event(1, 92), event(2, 13), event(3, 21), event(4, 90, 42),
            event(5, 91, 1), event(6, 21), event(7, 92, 64 | (16 << 16)),
            event(8, 13), event(9, 90), event(10, 91, 1, ph=1), event(11, 21),
            event(12, 13), event(13, 21), event(14, 91, 3)])
        self.assertEqual(count(data), dict(guest_intervals=2, passes=3, passes_per_frame=1.5,
                         lookups=2, six_face_matches=1, matches_by_level={1: 1}, copies=1,
                         copies_per_frame=0.5, copies_by_parent_width={'64 to 16': 1}))

    def test_rejects_short_wrong_or_saturated_capture(self):
        for data in (event(1, 13), event(2, 13) + event(1, 13),
                     event(1, 13) + event(2, 21) + event(3, 13),
                     event(1, 13) * (1 << 20)):
            with self.assertRaises(ValueError):
                count(data)


if __name__ == '__main__':
    unittest.main()
