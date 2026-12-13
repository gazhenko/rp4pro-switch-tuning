"""Synthetic data for late-frame sample accounting."""
import json
from pathlib import Path
import runpy
import unittest

sampler = runpy.run_path(str(Path(__file__).with_name('stall_samples.py')))


class Samples(unittest.TestCase):
    def setUp(self):
        self.bench = dict(t0_ns=10_000_000, frames=2, frametimes_ms=[100, 20],
                          gpu_mhz_avg=836, gpu_mhz_min=836)
        self.threads = [(i + 10, f'CPUCore_{i}') for i in range(3)]
        self.samples = [(k * 5_000_000, 0, 0, 0, 0, (0, 0, 0)) for k in range(30)]
        self.events = [
            (0, 2, 184, 1), (10, 3, 13, 0), (30, 3, 13, 0),
            (77, 11, 188, 8), (78, 10, 185, 0x123456), (80, 10, 185, 0x123456),
            (81, 10, 185, 0x123458), (82, 11, 187, 12), (83, 11, 189, 0),
            (84, 12, 186, 0), (85, 12, 188, 0), (115, 3, 13, 0),
            (115, 11, 187, 0), (135, 3, 13, 0)
        ]

    def read(self):
        raw = b''.join(sampler['EVENT'].pack(when * 1_000_000, tid, kind, 2, value, 0)
                       for when, tid, kind, value in self.events)
        return sampler['report'](self.bench, raw, self.threads, self.samples)

    def test_regions_and_times(self):
        data = self.read()
        self.assertEqual(data['samples_outside_gaps'], 2)
        self.assertEqual(data['samples_in_gaps'], 7)
        self.assertEqual(len(data['gaps']), 1)
        self.assertEqual(data['gaps'][0]['guest_ms'], 85)
        counts = data['gaps'][0]['samples']
        self.assertEqual(counts['CPUCore_0'], dict(translated=3, monitor_load_or_test=0, most_repeated_translated=2))
        self.assertEqual(counts['CPUCore_1'], dict(monitor=1, monitor_load_or_test=1, other=1, most_repeated_translated=0))
        self.assertEqual(counts['CPUCore_2'], dict(native=1, monitor_load_or_test=0, prelude=1, most_repeated_translated=0))
        self.assertNotIn(str(0x123456), json.dumps(data))

    def test_unavailable(self):
        self.events[0] = (0, 2, 184, 0)
        with self.assertRaisesRegex(ValueError, 'armed'):
            self.read()

    def test_wrong_thread(self):
        self.events.insert(5, (82, 44, 189, 0))
        with self.assertRaisesRegex(ValueError, 'unexpected thread'):
            self.read()


if __name__ == '__main__':
    unittest.main()
