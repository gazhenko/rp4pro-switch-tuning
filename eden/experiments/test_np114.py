"""Check the block timing patch against the ARM64 address space in EDEN_SRC."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.environ.get('EDEN_SRC'), 'Set EDEN_SRC to the RP4 source')
class BlockTrace(unittest.TestCase):
    def test_stages(self):
        path = Path('src/dynarmic/src/dynarmic/backend/arm64/address_space.cpp')
        text = (Path(os.environ['EDEN_SRC']) / path).read_text()
        if 'Rp4Stage(' not in text:
            patch = Path(__file__).with_name('np114.patch').resolve()
            with tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / path
                copy.parent.mkdir(parents=True)
                copy.write_text(text)
                subprocess.run(['git', 'apply', '--include=' + str(path), str(patch)],
                               cwd=tmp, check=True)
                text = copy.read_text()
        miss = text[text.index('CodePtr AddressSpace::GetOrEmit('):
                    text.index('void AddressSpace::FastDispatchClear')]
        self.assertLess(miss.index('return block_entry;'), miss.index('::Ev>(160)'))
        emit = text[text.index('EmittedBlockInfo AddressSpace::Emit('):
                    text.index('void AddressSpace::Link(')]
        calls = re.findall(r'Rp4Stage\((\d+)(.*)\);', miss + emit)
        self.assertEqual([int(n) for n, _ in calls], list(range(161, 170)))
        for n, args in calls:
            self.assertNotRegex(args, 'entry_point|descriptor|Location|ptr')
            if int(n) in (166, 167):
                self.assertEqual(args, ', block_references.size()')


if __name__ == '__main__':
    unittest.main()
