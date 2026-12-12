"""Check the actual Vulkan upload tracker in a patched Eden source tree.

EDEN_SRC points to the checkout root. Set CXX to override the compiler.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROGRAM = r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <limits>
#include <random>
#include <vector>
#include "video_core/buffer_cache/usage_tracker.h"

using VideoCommon::UsageTracker;

int main() {
    constexpr u64 bytes = 3 * 4096 + 67;
    UsageTracker tracker(bytes);
    tracker.Track(0, 4096);
    assert(tracker.IsUsed(4095, 1));
    assert(!tracker.IsUsed(4096, 4096));
    tracker.Reset();
    tracker.Track(4096, 4096);
    assert(!tracker.IsUsed(0, 4096));
    assert(tracker.IsUsed(4096, 4096));
    tracker.Reset();
    tracker.Track(64, 64);
    assert(!tracker.IsUsed(1024, 64));
    assert(!tracker.IsUsed(128, 1));
    tracker.Track(4095, 2);
    assert(tracker.IsUsed(4096, 1));
    assert(tracker.IsUsed(4095, 1));
    tracker.Reset();
    tracker.Track(63, 2);
    assert(tracker.IsUsed(64, 1));
    assert(tracker.IsUsed(0, 1)); // same 64-byte block
    assert(!tracker.IsUsed(63, 0));
    tracker.Reset();
    tracker.Track(0, 0);
    tracker.Track(bytes, 0);
    assert(!tracker.IsUsed(0, bytes));
    tracker.Track(bytes - 1, 1);
    assert(tracker.IsUsed(bytes - 1, 1));
    assert(!tracker.IsUsed(0, bytes - 3));
    tracker.Reset();
    // Never authorize a reorder for an invalid or overflowing range.
    const auto large = std::numeric_limits<u64>::max();
    assert(tracker.IsUsed(large, 2));
    assert(tracker.IsUsed(3, large));
    assert(tracker.IsUsed(bytes, 1));
    tracker.Track(large, 3);
    assert(tracker.IsUsed(0, 1));
    tracker.Reset();
    assert(!tracker.IsUsed(0, bytes));
    UsageTracker empty(0);
    assert(!empty.IsUsed(0, 0));
    assert(empty.IsUsed(0, 1));

    // Compare the word-based masks with a boolean-per-block model.
    std::mt19937 rng(1845);
    std::vector<bool> model((bytes + 63) / 64);
    for (unsigned epoch = 0; epoch < 3000; ++epoch) {
        tracker.Reset();
        std::fill(model.begin(), model.end(), false);
        for (unsigned op = 0; op < 16; ++op) {
            const u64 pos = rng() % bytes;
            const u64 len = std::min<u64>(rng() % (op % 3 ? 135 : 11000), bytes - pos);
            tracker.Track(pos, len);
            for (u64 i = pos / 64; len && i <= (pos + len - 1) / 64; ++i) {
                model[i] = true;
            }
            for (unsigned sample = 0; sample < 6; ++sample) {
                const u64 a = rng() % bytes;
                const u64 n = std::min<u64>(rng() % (sample % 2 ? 130 : 9500), bytes - a);
                bool used = false;
                for (u64 i = a / 64; n && i <= (a + n - 1) / 64; ++i) {
                    used |= model[i];
                }
                assert(tracker.IsUsed(a, n) == used);
            }
        }
    }
}
"""


class UploadUsage(unittest.TestCase):
    def test_buffer_ranges(self):
        src = Path(os.environ['EDEN_SRC']) / 'src'
        with tempfile.TemporaryDirectory() as folder:
            exe = str(Path(folder) / 'test')
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-O2', '-Wall',
                            '-Werror', '-fsanitize=undefined', '-fno-sanitize-recover=undefined',
                            '-I', str(src), '-x', 'c++', '-', '-o', exe],
                           input=PROGRAM, text=True, check=True)
            subprocess.run([exe], check=True)


if __name__ == '__main__':
    unittest.main()
