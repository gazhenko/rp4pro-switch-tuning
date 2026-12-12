"""Exercise the Paper Mario picker guard and routes without a device."""
import os
from pathlib import Path
import runpy
import shutil
import struct
import subprocess
import tempfile
import unittest


HERE = Path(__file__).parent
picker_visible = runpy.run_path(str(HERE / 'pm_picker.py'))['picker_visible']


def frame(picker, *, extra=True):
    w, h = 800, 450
    data = bytearray(bytes((240, 240, 240, 255)) * w * h)

    def box(x0, y0, x1, y1, shade):
        for y in range(y0, y1):
            data[4*(y*w+x0):4*(y*w+x1)] = bytes((shade, shade, shade, 255)) * (x1-x0)

    if picker:
        box(0, 0, 800, 149, 100)
        box(46, 174, 117, 180, 56)
        box(353, 218, 447, 335, 255)
        box(38, 403, 760, 405, 42)
    return struct.pack('<III', w, h, 1) + (bytes(4) if extra else b'') + data


class PickerTest(unittest.TestCase):
    def test_headers(self):
        for extra in (True, False):
            self.assertTrue(picker_visible(frame(True, extra=extra)))
            self.assertFalse(picker_visible(frame(False, extra=extra)))

    def test_bad_capture(self):
        for data in (b'', frame(True)[:-1], bytes(16)):
            with self.assertRaises(ValueError):
                picker_visible(data)

    def run_route(self, route, first, second=b''):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            for f in ('run_pm_bench.sh', 'run_pm_castle.sh', 'run_pm_play.sh', 'pm_picker.py'):
                shutil.copyfile(HERE / f, work / f)
            for script in ('shot', 'ingame', 'pad', 'title'):
                (work / f'{script}.sh').write_text('exit 0\n')
            (work / 'first').write_bytes(first)
            (work / 'second').write_bytes(second)
            (work / 'sleep').write_text('#!/bin/sh\nexit 0\n')
            (work / 'adb').write_text(
                '#!/bin/sh\ncat first\nmv second first 2>/dev/null || true\n')
            for f in ('sleep', 'adb'):
                (work / f).chmod(0o755)
            (work / 'bench.py').write_text(
                "import sys\nwith open('scored', 'a') as out: print(sys.argv[1], file=out)\n")
            result = subprocess.run(
                ['bash', f'run_pm_{route}.sh', 'example'], cwd=work,
                env=dict(os.environ, TRACE='', PATH=str(work) + os.pathsep + os.environ['PATH']),
                capture_output=True, text=True, timeout=12)
            scores = work / 'scored'
            return result.returncode, scores.read_text().splitlines() if scores.exists() else []

    def test_picker_skipped_and_castle_measured(self):
        self.assertEqual(self.run_route('bench', frame(True)), (3, []))
        self.assertEqual(self.run_route('castle', frame(True), frame(False)),
                         (0, ['example-castle']))
        self.assertEqual(self.run_route('play', frame(True)), (0, []))

    def test_blocked_or_incomplete_scenes(self):
        self.assertEqual(self.run_route('castle', frame(True), frame(True)), (3, []))
        self.assertEqual(self.run_route('castle', b''), (2, []))

    def test_ordinary_opening(self):
        self.assertEqual(self.run_route('bench', frame(False)), (0, ['example']))


if __name__ == '__main__':
    unittest.main()
