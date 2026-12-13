"""Exercise the ARM64 link table with the same unordered_dense header used by Eden."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


DRIVER = r"""
#include <ankerl/unordered_dense.h>
#include <cstdint>
namespace IR { using LocationDescriptor = std::uint64_t; }
using CodePtr = std::uintptr_t;
int main() {
    @TABLE@
    constexpr std::size_t boundary = 1 << 18;
    for (std::size_t i = 0; i < boundary; ++i) {
        auto& refs = block_references[i];
        if (i % 4 == 0) refs.insert(i + 1);
    }
    const auto before = reinterpret_cast<std::uintptr_t>(&block_references.at(0));
    block_references[boundary].insert(3);
    if (before != reinterpret_cast<std::uintptr_t>(&block_references.at(0))) return 1;
    if (block_references.size() != boundary + 1) return 2;
    for (std::size_t i = 0; i < boundary; ++i) {
        auto& refs = block_references.at(i);
        if (i % 4 != 0) {
            if (!refs.empty()) return 3;
        } else {
            if (refs.size() != 1 || !refs.contains(i + 1)) return 4;
        }
    }
    block_references[0].insert(2);
    block_references[0].insert(1);
    if (block_references.at(0).size() != 2) return 5;
    block_references.clear();
    if (!block_references.empty() || !block_references[0].empty()) return 6;
}
"""


@unittest.skipUnless(os.environ.get('EDEN_SRC'), 'Set EDEN_SRC to the patched source')
class LinkTable(unittest.TestCase):
    def test_growth_and_clear(self):
        src = Path(os.environ['EDEN_SRC'])
        header = src / 'src/dynarmic/src/dynarmic/backend/arm64/address_space.h'
        table, = [line.strip() for line in header.read_text().splitlines()
                  if line.strip().endswith(' block_references;')]
        if '::segmented_map<' not in table:
            patch = Path(__file__).with_name('np118.patch').read_text().splitlines()
            before, = [ln[1:].strip() for ln in patch if ln.startswith('-') and 'block_references;' in ln]
            self.assertEqual(before, table)
            table, = [ln[1:].strip() for ln in patch if ln.startswith('+') and 'block_references;' in ln]
        include = os.environ.get('UNORDERED_DENSE_INCLUDE')
        if not include:
            candidates = list(src.glob('.cache/cpm/unordered_dense/*/include/ankerl/unordered_dense.h'))
            self.assertEqual(len(candidates), 1, 'Set UNORDERED_DENSE_INCLUDE to Eden’s include path')
            include = str(candidates[0].parents[1])
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'links'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-O2',
                            '-I', include, '-x', 'c++', '-', '-o', str(exe)],
                           input=DRIVER.replace('@TABLE@', table), text=True, check=True)
            status = subprocess.run([exe], timeout=15).returncode
            self.assertNotEqual(status, 1, 'Growth relocated existing sets at the 262,145th entry')
            self.assertEqual(status, 0)


if __name__ == '__main__':
    unittest.main()
