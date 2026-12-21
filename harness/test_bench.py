"""Offline tests for the SurfaceFlinger timing, frame pacing and Mario Kart scene checks."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace


class BenchTest(unittest.TestCase):
    def capture(self, new, seconds=3, empty_first=False, raw_path=""):
        clock = 0.0
        epoch = 10_000_000_000
        old = list(range(-2520, 1, 20))   # old scene at 50 fps

        def sleep(delay):
            nonlocal clock
            clock += delay

        def shell(args, **kwargs):
            cmd = args[-1]
            if '--list' in cmd:
                out = 'SurfaceView[dev.eden.eden_emulator/test](BLAST)#1\n'
            elif '--latency' in cmd and empty_first and clock == 0:
                out = ''
            elif '--latency' in cmd:
                times = (old + [t for t in new if t <= round(clock * 1000)])[-127:]
                out = '16666667\n' + ''.join(f'0 {epoch + t * 1_000_000} 0\n' for t in times)
                out += '0 9223372036854775807 0\n0 0 0\n'
            else:
                out = '51\n836000\n78400\n'
            return SimpleNamespace(stdout=out, returncode=0)

        path = Path(__file__).with_name('bench.py')
        with tempfile.TemporaryDirectory() as d, \
                patch.dict('os.environ', EDEN_PKG='dev.eden.eden_emulator', RP4_SF_CAPTURE=raw_path), \
                patch.object(sys, 'argv', [str(path), 'test', str(seconds), d]), \
                patch('subprocess.run', shell), patch('time.sleep', sleep), \
                patch('time.monotonic', lambda: clock), patch('time.time', lambda: clock), \
                contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path(str(path), run_name='__main__')
            return json.loads(next(Path(d).glob('*.json')).read_text())

    def test_excludes_history_and_stops_at_requested_duration(self):
        sample = self.capture(range(40, 5000, 40))
        self.assertEqual(sample['fps_avg'], 25)
        self.assertEqual(sample['seconds'], 3)
        self.assertEqual(sample['frames'], 75)
        self.assertGreater(sample['t0_ns'], 10_000_000_000)
        self.assertEqual(sample['gpu_mhz_avg'], 836)
        self.assertEqual(sample['gpu_load_pct_avg'], 51)
        self.assertEqual(sample['cpu_temp_c'][0], 78.4)

    def test_optional_display_capture_preserves_output_and_existing_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'timing.txt'
            frames = range(40, 5000, 40)
            self.assertEqual(self.capture(frames, raw_path=str(path)), self.capture(frames))
            text = path.read_text()
            self.assertGreater(text.count('16666667\n'), 1)
            self.assertNotIn('SurfaceView', text)
            with self.assertRaises(FileExistsError):
                self.capture(frames, raw_path=str(path))
            self.assertEqual(text, path.read_text())

    def test_missing_initial_dump_cannot_reintroduce_history(self):
        with self.assertRaises(SystemExit):
            self.capture(range(40, 5000, 40), empty_first=True)

    def test_real_stall_counts_in_average(self):
        sample = self.capture([t for t in range(40, 5000, 40) if not 800 < t < 2000])
        self.assertEqual(sample['ft_ms_max'], 1200)
        self.assertEqual(sample['seconds'], 3)
        self.assertEqual(sample['frames'], 46)

    def test_rejects_truncated_capture(self):
        with self.assertRaises(SystemExit):
            self.capture(range(40, 2000, 40))

    def test_rejects_buffer_overrun(self):
        with self.assertRaises(SystemExit):
            self.capture(range(1, 5000))


class FramePacingTest(unittest.TestCase):
    def setUp(self):
        self.summarize = runpy.run_path(str(Path(__file__).with_name('frame_pacing.py')))['summarize']

    def test_two_refreshes_with_early_and_late_frames(self):
        row = self.summarize([16.661, 33.32, 33.33, 49.98, 66.64], 30)
        self.assertEqual(row['at_target_interval_pct'], 40)
        self.assertEqual((row['short'], row['long'], row['at_least_double']), (1, 2, 1))

    def test_one_refresh_and_a_stall(self):
        row = self.summarize([16.66, 16.66, 166.68], 60)
        self.assertEqual(row['fps_avg'], 15)
        self.assertEqual(row['at_target_interval_pct'], 66.67)
        self.assertEqual(row['at_least_double'], 1)
        self.assertEqual(row['p99_ms'], 166.68)

    def test_extra_refreshes_distinguish_short_delays_and_stalls(self):
        row = self.summarize([16.66, 33.32, 49.98, 100.0, 116.63], 30)
        self.assertEqual(row['one_refresh_late'], 1)
        self.assertEqual(row['extra_refreshes'], 1 + 4 + 5)
        self.assertEqual(row['extra_refreshes_over_100ms'], 5)
        row = self.summarize([16.66, 33.32, 33.33, 416.53], 60)
        self.assertEqual(row['one_refresh_late'], 2)
        self.assertEqual(row['extra_refreshes'], 26)
        self.assertEqual(row['extra_refreshes_over_100ms'], 24)

    def test_invalid_capture(self):
        for intervals in ([], [0], [-10], [float('nan')]):
            with self.assertRaises(ValueError):
                self.summarize(intervals, 30)


class MenuTest(unittest.TestCase):
    def test_waits_for_highlight_and_verifies_cursor_after_moving(self):
        script = Path(__file__).with_name('mk8d_menu.sh').resolve()
        # Feed delayed highlights to the real selection loop. No input is
        # allowed while the row is unknown, and one down press should suffice.
        commands = """
            source "$1"
            menu_row() { read -r row && echo "$row"; }
            sleep() { :; }
            bash() { echo "$2"; }
            select_row 2
        """
        result = subprocess.run(
            ["bash", "-c", commands, "test", str(script)], check=True,
            input="-1\n" * 6 + "1\n2\n", text=True, capture_output=True,
        )
        self.assertEqual(result.stdout.splitlines(), ["down"])


class KartHudTest(unittest.TestCase):
    visible = staticmethod(runpy.run_path(str(Path(__file__).with_name('mk8d_hud.py')))['visible'])

    def setUp(self):
        self.raw = bytearray(struct.pack('<IIII', 800, 449, 1, 1)) + bytearray(800 * 449 * 4)

    def fill(self, x0, y0, x1, y1, rgb):
        for y in range(y0, y1):
            for x in range(x0, x1):
                i = 16 + (y * 800 + x) * 4
                self.raw[i:i+3] = bytes(rgb)

    def test_coin_alone_is_not_a_race(self):
        self.fill(33, 406, 53, 426, (240, 199, 20))
        self.assertFalse(self.visible(self.raw, 'race'))
        for x, y in [(104, 407), (113, 415)]:
            self.fill(x, y, x + 9, y + 8, (230, 230, 230))
        self.assertTrue(self.visible(self.raw, 'race'))
        self.assertFalse(self.visible(self.raw, 'prompt'))
        self.assertFalse(self.visible(self.raw[:-1], 'race'))

    def test_rupee_counts_as_the_coin(self):
        self.fill(33, 406, 53, 426, (48, 147, 60))
        self.assertFalse(self.visible(self.raw, 'race'))
        for x, y in [(104, 407), (113, 415)]:
            self.fill(x, y, x + 9, y + 8, (230, 230, 230))
        self.assertTrue(self.visible(self.raw, 'race'))
        self.assertFalse(self.visible(self.raw, 'prompt'))

    def test_prompt_is_not_a_race(self):
        self.fill(235, 195, 560, 260, (252, 201, 0))
        self.assertTrue(self.visible(self.raw, 'prompt'))
        self.assertFalse(self.visible(self.raw, 'race'))


if __name__ == "__main__":
    unittest.main()
