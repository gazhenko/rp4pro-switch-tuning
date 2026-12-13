"""Run with python3 -I tools/edentrace/test_guest_gaps.py."""
from pathlib import Path
import runpy
import struct
import tempfile
import unittest

module = runpy.run_path(str(Path(__file__).with_name('guest_gaps.py')))
report = module['report']
MS = 1_000_000


class GuestGaps(unittest.TestCase):
    def setUp(self):
        self.cpu = [(6, 'CPUCore_1'), (4, 'CPUCore_0'), (5, 'CPUCore_2'), (1, 'unrelated')]
        self.samples = [(i * MS, 2_500_000, 0, 0, 0, (i * MS, i * MS // 2, 0, i * MS))
                        for i in range(0, 201, 5)]
        self.bench = dict(t0_ns=10 * MS, frames=4, frametimes_ms=[16.667, 50, 16.667, 16.666],
                          gpu_mhz_min=1000, gpu_mhz_avg=1000)
        self.calls = [(i, 1, 13, 2) for i in (4, 12, 72, 100, 175)]

    def read(self, extra=()):
        raw = b''.join(struct.pack('<QIHHII', t * MS, tid, ev, phase, 0, 0)
                       for t, tid, ev, phase in sorted(self.calls + list(extra), key=lambda e: e[0]))
        return report(self.bench, raw, self.cpu, self.samples)

    def test_full_intervals_and_inner_counter_samples(self):
        r = self.read()
        self.assertEqual(len(r['gaps']), 1)
        g = r['gaps'][0]
        self.assertEqual((g['start_ms'], g['guest_ms'], g['sampled_ms']), (2, 60, 55))
        self.assertEqual(g['game_cpu_pct'], [50, 100, 0])
        self.assertEqual(g['gpu_pct'], 50)
        self.assertIsNone(g['compile_ms'])
        self.assertNotIn('unrelated', str(r))

    def test_overlap_and_threads(self):
        g = self.read([(8, 6, 160, 0), (19, 6, 160, 1),
                       (15, 4, 160, 0), (89, 4, 160, 1)])['gaps'][0]
        self.assertEqual(g['compile_ms'], [57, 7, 0])

    def test_tied_boundary_and_inherited_name(self):
        self.cpu[-1] = (7, 'CPUCore_0')
        pair = [(15, 4, 160, 0), (20, 4, 160, 1), (20, 4, 160, 0), (21, 4, 160, 1)]
        self.assertEqual(self.read(pair)['gaps'][0]['compile_ms'], [6, 0, 0])
        with self.assertRaises(ValueError):
            self.read(pair + [(16, 7, 160, 0), (19, 7, 160, 1)])

    def test_reject_bad_clock_or_duplicate_roles(self):
        self.bench['gpu_mhz_min'] = 500
        with self.assertRaises(ValueError):
            self.read()
        self.bench['gpu_mhz_min'] = 1000
        self.cpu[-1] = (7, 'CPUCore_0')
        with self.assertRaises(ValueError):
            self.read()

    def test_missing_or_reset_counters(self):
        self.samples = self.samples[8:]
        with self.assertRaises(ValueError):
            self.read()
        self.setUp()
        self.samples[14] = (*self.samples[14][:5], (0, 0, 0, 0))
        with self.assertRaises(ValueError):
            self.read()

    def test_incomplete_trace(self):
        self.calls = self.calls[:-1]
        with self.assertRaises(ValueError):
            self.read()

    def test_gtl_sample_with_no_display_file(self):
        read = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'gtl/gtl.py'))['load_samples']
        header = struct.pack('<4sIi16s', b'GTL1', 1, 33, b'CPUCore_1')
        sample = struct.pack('<Q4IQ', 100, 2, 3, 4, 5, 200)
        with tempfile.TemporaryDirectory() as root:
            f = Path(root) / 'sampler.bin'
            f.write_bytes(header + sample)
            threads, rows = read(f)
            self.assertEqual(threads, [(33, 'CPUCore_1')])
            self.assertEqual(rows, [(100, 2, 3, 4, 5, (200,))])
            for invalid in (header + sample[:-1], b'GTL1', header[:-1], b'junkdata'):
                f.write_bytes(invalid)
                with self.assertRaises(ValueError):
                    read(f)


if __name__ == '__main__':
    unittest.main()
