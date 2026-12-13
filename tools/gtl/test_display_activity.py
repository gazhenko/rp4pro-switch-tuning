from pathlib import Path
import runpy
import unittest

report = runpy.run_path(str(Path(__file__).with_name('display_activity.py')))['report']


class DisplayActivity(unittest.TestCase):
    def setUp(self):
        self.bench = dict(t0_ns=11_000_000, frames=3, frametimes_ms=[16.7, 50.0, 16.7],
                          gpu_mhz_min=836, gpu_mhz_avg=836)
        self.raw = ''.join(f'0 {t} 0\n' for t in (2, 11_000_000, 27_700_000, 27_700_000,
                                                  77_700_000, 94_400_000, 2**63 - 1))
        self.threads = [(11, 'CPUCore_2'), (10, 'CPUCore_1'), (9, 'CPUCore_0')]
        # 100%, 50% and 25% in thread order. GPU active half of each 5 ms.
        self.samples = [(k * 5_000_000, 2_090_000, 0, 0, 0,
                         (k * 5_000_000, k * 2_500_000, k * 1_250_000)) for k in range(22)]

    def measure(self):
        return report(self.bench, self.raw, self.threads, self.samples)

    def test_overlap_and_whole_samples(self):
        data = self.measure()
        self.assertEqual(data['late'], 1)
        self.assertEqual(data['gaps'], [
            dict(start_ms=16.7, display_ms=50, sampled_ms=45,
                 game_cpu_pct=[25, 50, 100], gpu_pct=50)])
        self.assertEqual(data['window']['sampled_ms'], 75)

    def test_mismatched_intervals(self):
        self.bench['frametimes_ms'][1] = 49.999
        with self.assertRaises(ValueError):
            self.measure()

    def test_short_capture(self):
        self.samples = self.samples[3:]
        with self.assertRaises(ValueError):
            self.measure()

    def test_ambiguous_thread(self):
        self.threads.append((12, 'CPUCore_0'))
        with self.assertRaises(ValueError):
            self.measure()

    def test_changed_frequency(self):
        self.bench['gpu_mhz_min'] = 688
        with self.assertRaises(ValueError):
            self.measure()


if __name__ == '__main__':
    unittest.main()
