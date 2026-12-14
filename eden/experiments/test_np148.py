"""Check the fragment usage window of the np148 experiment in a patched Eden source tree.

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
#include <random>
#include <vector>
#include "video_core/buffer_cache/fragment_usage.h"

using VideoCommon::FragmentUsage;

struct Use {
    u64 first_block;
    u64 last_block;
    u64 tick;
};

int main() {
    constexpr u64 bytes = 5 * 4096 + 200;

    // A buffer no fragment job ever used never asks for a wait.
    {
        FragmentUsage usage(bytes);
        for (u64 tick = 1; tick < 10; ++tick) {
            assert(!usage.IsUsed(0, bytes));
            assert(usage.StaleTick() == 0);
            usage.EndFrame(tick);
        }
    }

    // A use is visible in its own frame and the two after it, then leaves its tick behind.
    {
        FragmentUsage usage(bytes);
        usage.Track(4096, 64);
        assert(usage.IsUsed(4096, 1));
        assert(!usage.IsUsed(0, 4096));
        usage.EndFrame(7);
        assert(usage.IsUsed(4096, 1));
        usage.EndFrame(9);
        assert(usage.IsUsed(4096, 1));
        assert(usage.StaleTick() == 0);
        usage.EndFrame(12);
        assert(!usage.IsUsed(4096, 1));
        assert(usage.StaleTick() == 7);
        // Frames without uses do not move the tick.
        usage.EndFrame(15);
        usage.EndFrame(18);
        usage.EndFrame(21);
        assert(usage.StaleTick() == 7);
    }

    // A range outside the buffer blocks every upload until its frame is dropped.
    {
        FragmentUsage usage(bytes);
        usage.Track(bytes, 8);
        assert(usage.IsUsed(0, 1));
        usage.EndFrame(1);
        usage.EndFrame(2);
        usage.EndFrame(3);
        assert(!usage.IsUsed(0, 1));
        assert(usage.StaleTick() == 1);
    }

    // Random frames against a model that remembers every use. The rule under test: an upload
    // may skip the wait on fragment work when no tracked frame uses its range and the GPU has
    // finished the stale tick. It must never skip while an intersecting use is unfinished.
    std::mt19937 rng(148);
    for (unsigned run = 0; run < 400; ++run) {
        FragmentUsage usage(bytes);
        std::vector<Use> uses;
        u64 tick = 1;      // tick of the submission being recorded
        u64 gpu_done = 0;  // last tick the GPU has finished
        const unsigned lag = rng() % 9; // how far the GPU may fall behind, in ticks
        unsigned skips = 0;
        for (unsigned frame = 0; frame < 40; ++frame) {
            const unsigned submissions = 1 + rng() % 4;
            for (unsigned s = 0; s < submissions; ++s) {
                for (unsigned op = 0; op < 6; ++op) {
                    const u64 pos = rng() % bytes;
                    const u64 len = 1 + std::min<u64>(rng() % (op % 2 ? 9000 : 150), bytes - pos - 1);
                    if (rng() % 3 == 0) {
                        usage.Track(pos, len);
                        uses.push_back({pos / 64, (pos + len - 1) / 64, tick});
                        continue;
                    }
                    const bool skip = !usage.IsUsed(pos, len) && gpu_done >= usage.StaleTick();
                    if (!skip) {
                        continue;
                    }
                    ++skips;
                    for (const Use& use : uses) {
                        const bool overlap =
                            use.first_block <= (pos + len - 1) / 64 && pos / 64 <= use.last_block;
                        assert(!overlap || use.tick <= gpu_done);
                    }
                }
                ++tick; // submit
                const u64 newest = tick - 1;
                const u64 floor = newest > lag ? newest - lag : 0;
                gpu_done = std::max(gpu_done, floor + (lag ? rng() % (newest - floor + 1) : 0));
            }
            usage.EndFrame(tick);
        }
        // With a GPU that keeps up, some uploads must get through.
        assert(lag > 2 || skips > 0);
    }
}
"""


class FragmentWindow(unittest.TestCase):
    def test_window(self):
        src = Path(os.environ['EDEN_SRC']) / 'src'
        with tempfile.TemporaryDirectory() as folder:
            exe = str(Path(folder) / 'test')
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-O2', '-Wall',
                            '-Werror', '-fsanitize=undefined,address',
                            '-fno-sanitize-recover=undefined',
                            '-I', str(src), '-x', 'c++', '-', '-o', exe],
                           input=PROGRAM, text=True, check=True)
            subprocess.run([exe], check=True)


if __name__ == '__main__':
    unittest.main()
