from pathlib import Path
import runpy
import unittest

reader = runpy.run_path(str(Path(__file__).with_name('downloads.py')))
analyze = reader['analyze']


def mark(t, k=5, arg=0, tid=4):
    return reader['EVENT'].pack(t, tid, k, 0 if k == 5 else 2, arg, 0)


def copy(t, flags, caller=1):
    return b''.join(mark(t+i, i+112, x) for i, x in enumerate(
        (1920 | (1080 << 16), 1280 | (720 << 16), 5529600, flags, 42, caller)))


class Downloads(unittest.TestCase):
    def test_unrelated_active_attachment_and_padding(self):
        flags = 1 | (2 << 8) | (1 << 16) | (1 << 20)
        raw = (mark(1) + mark(2, 21) + mark(3, 23, 512 | (288 << 14) | (5 << 28))
               + copy(4, flags) + mark(10, 22) + mark(11) + copy(12, flags))
        self.assertEqual(analyze(raw), dict(composite_intervals=1, calls=1, groups=[
            dict(image='1920x1080', first_extent='1280x720', format_id=42,
                 first_buffer_bytes=5529600, destinations=2, regions=1, aspect_mask=1,
                 active_area='512x288x5', source_is_attachment=False, calls=1)]))

    def test_same_attachment_and_no_active_pass(self):
        flags = 1 | (1 << 8) | (1 << 20)
        raw = (mark(1) + mark(2, 21) + mark(3, 23, 1920 | (1080 << 14) | (1 << 28))
               + copy(4, flags | (3 << 16)) + mark(10, 22) + mark(11)
               + copy(12, flags, 1234) + copy(19, flags, 5678) + mark(26))
        a = analyze(raw)
        self.assertEqual(a['calls'], 3)
        self.assertEqual(len(a['groups']), 2)
        self.assertIsNone(a['groups'][0]['active_area'])
        self.assertTrue(a['groups'][1]['source_is_attachment'])

    def test_malformed_and_contradictory(self):
        data = copy(2, 257)
        for fragment in [data[:-reader['EVENT'].size], copy(2, 257 | 1 << 16),
                         copy(2, 257 | 1 << 17), data[reader['EVENT'].size:],
                         copy(2, 0), data[:-1], mark(2, 21) + data, mark(2, 112, tid=3)]:
            with self.assertRaises(ValueError):
                analyze(mark(1) + fragment + mark(12))


if __name__ == '__main__':
    unittest.main()
