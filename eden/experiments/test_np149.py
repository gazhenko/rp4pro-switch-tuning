"""Check the pending image record of the np149 experiment in a patched Eden source tree.

EDEN_SRC points to the checkout root. Set CXX to override the compiler.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROGRAM = r"""
#include <array>
#include <cassert>
#include <cstdint>
#include <random>
#include <vector>
#include "video_core/renderer_vulkan/rp4_pending_images.h"

using Images = Vulkan::Rp4PendingImages<std::uint32_t>;

int main() {
    // Nothing is pending before a pass ends or after a wait is recorded.
    {
        Images pending;
        assert(!pending.Dirty() && !pending.Pending(1));
        const std::array<std::uint32_t, 2> targets{1, 2};
        pending.Note(targets);
        assert(pending.Dirty() && pending.Pending(1) && pending.Pending(2) && !pending.Pending(3));
        pending.Clear();
        assert(!pending.Dirty() && !pending.Pending(1));
    }

    // A pass with unknown targets makes every image pending until the next wait.
    {
        Images pending;
        pending.NoteUnknown();
        assert(pending.Dirty() && pending.Pending(7));
        const std::array<std::uint32_t, 1> target{1};
        pending.Note(target);
        assert(pending.Pending(7));
        pending.Clear();
        assert(!pending.Pending(7) && !pending.Pending(1));
    }

    // More images than the record holds: every image counts as pending.
    {
        Images pending;
        for (std::uint32_t image = 0; image < Images::MAX_IMAGES; ++image) {
            const std::array<std::uint32_t, 1> target{image};
            pending.Note(target);
        }
        assert(!pending.Pending(1000));
        const std::array<std::uint32_t, 1> known{5};
        pending.Note(known);
        assert(!pending.Pending(1000));
        const std::array<std::uint32_t, 1> extra{999};
        pending.Note(extra);
        assert(pending.Pending(1000) && pending.Pending(999));
    }

    // Random command streams against a model of the driver. Fragment jobs run in order.
    // A barrier that asks for the fragment wait sets a flag that the next slot 2 job takes:
    // that job then follows every fragment job sent before it. Slot 2 jobs run in order.
    // The rule under test: a slot 2 job that reads an image may skip asking for the wait when
    // the image is not pending. It must still run after every fragment job that wrote the image.
    std::mt19937 rng(149);
    for (unsigned run = 0; run < 2000; ++run) {
        constexpr unsigned image_count = 12;
        Images pending;
        std::vector<std::vector<std::uint32_t>> writers(image_count); // fragment job numbers
        std::uint32_t frag_jobs = 0;   // fragment jobs sent so far
        std::uint32_t covered = 0;     // slot 2 follows fragment jobs numbered below this
        bool driver_wait = false;      // the driver's flag
        unsigned skips = 0, reads = 0;
        const auto record_wait = [&] {
            pending.Clear();
            driver_wait = true;
        };
        const auto slot2_job = [&] {
            if (driver_wait) {
                covered = frag_jobs;
                driver_wait = false;
            }
        };
        for (unsigned step = 0; step < 300; ++step) {
            switch (rng() % 8) {
            case 0:
            case 1:
            case 2: { // a tracked render pass ends
                std::array<std::uint32_t, 3> targets;
                const unsigned count = 1 + rng() % 3;
                for (unsigned i = 0; i < count; ++i) {
                    targets[i] = rng() % image_count;
                    writers[targets[i]].push_back(frag_jobs);
                }
                ++frag_jobs;
                pending.Note(std::span(targets.data(), count));
                break;
            }
            case 3: { // a pass the scheduler does not track
                writers[rng() % image_count].push_back(frag_jobs);
                ++frag_jobs;
                pending.NoteUnknown();
                break;
            }
            case 4: // other work outside a pass: records the wait, may or may not be a slot 2 job
                if (pending.Dirty()) {
                    record_wait();
                }
                if (rng() % 2) {
                    slot2_job();
                }
                break;
            case 5: { // a transfer that draws into an image keeps its own barriers
                if (pending.Dirty()) {
                    record_wait();
                }
                writers[rng() % image_count].push_back(frag_jobs);
                ++frag_jobs;
                driver_wait = true;
                break;
            }
            default: { // a slot 2 job that reads one image
                const std::uint32_t image = rng() % image_count;
                ++reads;
                if (pending.Pending(image)) {
                    record_wait();
                } else {
                    ++skips;
                }
                slot2_job();
                for (const std::uint32_t job : writers[image]) {
                    assert(job < covered);
                }
                break;
            }
            }
        }
        assert(reads == 0 || skips > 0);
    }
}
"""


class PendingImages(unittest.TestCase):
    def test_pending_images(self):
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
