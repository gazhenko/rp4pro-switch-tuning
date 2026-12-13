"""Counter alignment and decoder edge cases."""
from pathlib import Path
import runpy
import struct
import tempfile
import unittest

reader = runpy.run_path(str(Path(__file__).with_name('window.py')))
decode = reader['decode']
window = reader['window']


def trace(*times):
    return b''.join(reader['EVENT'].pack(t, 1, 5, 0, 0, 0) for t in times)


def record(timestamp, triangles):
    blocks = [[0] * 64 for _ in range(3)]
    blocks[1][decode['TILER']['TRIANGLES']] = triangles
    blocks[2][decode['SC']['EXEC_CORE_ACTIVE']] = 10
    blocks[2][decode['SC']['FRAG_WARPS']] = 20
    return timestamp, blocks


class CounterWindow(unittest.TestCase):
    def test_complete_intervals(self):
        recs = [record(t, t) for t in (5, 10, 20, 30, 40)]
        out = window(recs, trace(10, 16, 20, 30, 31))
        self.assertEqual(out['samples'], 2)
        self.assertEqual(out['composition_starts'], 3)
        self.assertEqual(out['device_totals']['TRIANGLES'], 50)
        self.assertEqual(out['per_composition']['TRIANGLES'], 16.67)
        self.assertEqual(out['shader_cores'], 1)

    def test_invalid_timestamps(self):
        recs = [record(t, 0) for t in (2, 5)]
        for times in [(8, 9), (0, 1, 7), (4, 5), (1, 1, 2), (1,)]:
            with self.subTest(times=times), self.assertRaises(ValueError):
                window(recs, trace(*times))
        with self.assertRaises(ValueError):
            window(recs[::-1], trace(1, 3, 8))

    def test_sample_lengths(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'samples'
            for size in (0, 257, 1024):
                f.write_bytes(struct.pack('<QI', 1, size) + bytes(768))
                with self.assertRaises(ValueError):
                    decode['load'](f)
            f.write_bytes(struct.pack('<QI', 1, 768) + bytes(768))
            self.assertEqual(decode['summarize'](f)['blocks'], 3)
            with self.assertRaises(ValueError):
                decode['summarize_samples'](decode['load'](f) + [(2, [[0]*64]*2)])


if __name__ == '__main__':
    unittest.main()
