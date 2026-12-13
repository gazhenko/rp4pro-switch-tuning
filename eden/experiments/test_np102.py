"""Check the per-core delay in np102 using the release interrupt and sleep stubs."""
from pathlib import Path
import os
import runpy
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.environ.get('EDEN_SRC'), 'Set EDEN_SRC to the RP4 source')
class ShortFirstCore(unittest.TestCase):
    def test_budgets(self):
        idle = runpy.run_path('eden/test_idle.py')
        src = Path(os.environ['EDEN_SRC']) / 'src/core/hle/kernel/physical_core.cpp'
        text = src.read_text()
        # Run against the separately patched experiment or its unmodified base.
        patch = Path(__file__).with_name('np102.patch').read_text()
        hunk = patch.split('+++ b/src/core/hle/kernel/physical_core.cpp\n')[1]
        old = '\n'.join(line[1:] for line in hunk.splitlines() if line.startswith('-'))
        new = '\n'.join(line[1:] for line in hunk.splitlines() if line.startswith('+'))
        self.assertIn('m_core_index == 0', new)
        if old in text:
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        self.assertIn(new, text)
        start = text.index('void PhysicalCore::Idle()')
        code = text[start:text.index('} // namespace Kernel', start)]
        code = code.replace('#if defined(__ANDROID__) && defined(__aarch64__)', '#if 1')
        code = code.replace('std::chrono::steady_clock::now()', 'FakeClock::now()')
        code = code.replace('asm volatile("yield");', 'Tick();')
        cases = idle['CASES'].replace('parked(18, 0, false, 19);', '''
    parked(18, 0, false, 9);
    parked(32, 0, false, 9);
    parked(32, 1, false, 33);
    parked(4, 0, false, 5);
    parked(8, 2, false, 9);
    parked(0, 1, false, 0);''')
        self.assertIn('parked(32, 0, false, 9);', cases)
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'short'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-pthread', '-O2', '-x', 'c++', '-', '-o', exe],
                           text=True, input=idle['STUBS'] + code + cases, check=True)
            subprocess.run([exe], timeout=10, check=True)


if __name__ == '__main__':
    unittest.main()
