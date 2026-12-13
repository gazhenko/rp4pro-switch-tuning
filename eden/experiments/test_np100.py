#!/usr/bin/env python3
"""Exercise the Android thread priority choices in the np100 experiment."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

MAIN = r"""
#include <cassert>
#include <string_view>
using namespace std::literals;
@CODE@
int main() {
    constexpr auto game = "CPUCore_1"sv;
    for (auto mode : {""sv, "unknown"sv}) {
        for (auto name : {game, "GPU"sv, "VulkanWorker"sv, "VulkanPresent"sv}) {
            assert(Rp4TestNice(mode, name) == 0);
        }
    }
    for (auto mode : {"game"sv, "render"sv, "night"sv}) {
        for (auto name : {"CPUCore_4"sv, "CPUCore_12"sv, "CPUThread"sv, "Mixer"sv,
                          "HostTiming"sv, "AudioRenderer"sv, "VulkanWorker2"sv, "GPUFencing"sv}) {
            assert(Rp4TestNice(mode, name) == 0);
        }
        for (auto name : {"CPUCore_0"sv, game, "CPUCore_2"sv}) {
            assert(Rp4TestNice(mode, name) == (mode == "render"sv ? 0 : -16));
        }
        assert(Rp4TestNice(mode, "CPUCore_3") == (mode == "night"sv ? -16 : 0));
        for (auto name : {"GPU"sv, "VulkanWorker"sv}) {
            assert(Rp4TestNice(mode, name) == (mode == "game"sv ? 0 : -16));
        }
        for (auto name : {"VulkanPresent"sv, "GPUFencingThread"sv}) {
            assert(Rp4TestNice(mode, name) == (mode == "game"sv ? 0 : -4));
        }
    }
}
"""


class ThreadPriority(unittest.TestCase):
    def test_modes(self):
        patch = Path(__file__).with_name('np100.patch').read_text()
        s = '\n'.join(line[1:] for line in patch.splitlines() if line.startswith('+'))
        start = s.index('constexpr int Rp4TestNice(')
        code = s[start:s.index('\n}', start) + 2]
        if os.environ.get('EDEN_SRC'):
            src = (Path(os.environ['EDEN_SRC']) / 'src/common/thread.cpp').read_text()
            if 'Rp4TestNice(' in src:
                self.assertIn(code, src)
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'priorities'
            subprocess.run(['c++', '-std=c++20', '-x', 'c++', '-', '-o', str(exe)],
                           input=MAIN.replace('@CODE@', code), text=True, check=True)
            subprocess.run([exe], check=True)


if __name__ == '__main__':
    unittest.main()
