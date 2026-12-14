"""Check the np151 rules for the pending image record against a model of the driver.

The model keeps what np149's test left out: the driver hands a requested wait on fragment
work to the next batch, and a batch with a fragment job and no vertex job (a pass that only
clears) drops it. np151 therefore empties the record only when a slot 2 job is known to take
the wait, and counts every image as pending after work that may draw into an image the
scheduler does not track. The same streams run with np149's rule to show the model finds the
hole.

EDEN_SRC points to the checkout root. Set CXX to override the compiler.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROGRAM = r"""
#include <array>
#include <cstdint>
#include <cstdio>
#include <random>
#include <span>
#include <vector>
#include "video_core/renderer_vulkan/rp4_pending_images.h"

using Images = Vulkan::Rp4PendingImages<std::uint32_t>;

struct Result {
    unsigned reads = 0, skips = 0, violations = 0;
};

// One random command stream. np149_rule: empty the record whenever the wait barrier is
// recorded and trust transfers' own barriers, as np149 did.
static Result Run(std::mt19937& rng, bool np149_rule) {
    constexpr unsigned image_count = 12;
    Result result;
    Images pending;
    bool wait_due = false;                                  // scheduler: barrier W not yet recorded
    std::vector<std::vector<std::uint32_t>> writers(image_count); // fragment job numbers
    std::uint32_t frag_jobs = 0;   // fragment jobs sent so far
    std::uint32_t covered = 0;     // slot 2 follows fragment jobs numbered below this
    bool asked = false;            // driver: a barrier asked for the wait, no batch took it yet
    bool held = false;             // driver: the wait is held for the next slot 2 job

    // Driver. A batch with vertex or compute jobs keeps a requested wait for the next slot 2
    // job. A batch with only a fragment job drops it.
    const auto vertex_batch = [&] { held |= asked; asked = false; };
    const auto fragment_only_batch = [&] { asked = false; };
    const auto slot2_batch = [&] {
        vertex_batch();
        if (held) {
            covered = frag_jobs;
            held = false;
        }
    };
    const auto fragment_job = [&](std::uint32_t image) { writers[image].push_back(frag_jobs); };

    // Scheduler::RequestOutsideRenderPassOperationContext(false, no_image_writes).
    const auto outside = [&](bool no_image_writes) {
        if (!np149_rule && !no_image_writes) {
            pending.NoteUnknown();
        }
        const bool due = np149_rule ? pending.Dirty() : wait_due;
        if (!due) {
            return;
        }
        wait_due = false;
        if (np149_rule) {
            pending.Clear();
        }
        asked = true; // barrier W: fragment stages -> all commands
    };

    for (unsigned step = 0; step < 300; ++step) {
        switch (rng() % 12) {
        case 0:
        case 1:
        case 2: { // a tracked render pass with draws
            std::array<std::uint32_t, 3> targets;
            const unsigned count = 1 + rng() % 3;
            vertex_batch();
            for (unsigned i = 0; i < count; ++i) {
                targets[i] = rng() % image_count;
                fragment_job(targets[i]);
            }
            ++frag_jobs;
            pending.Note(std::span(targets.data(), count));
            wait_due = true;
            break;
        }
        case 3: { // a tracked render pass that only clears: no vertex job
            const std::array<std::uint32_t, 1> target{static_cast<std::uint32_t>(rng() % image_count)};
            fragment_only_batch();
            fragment_job(target[0]);
            ++frag_jobs;
            pending.Note(target);
            wait_due = true;
            break;
        }
        case 4: { // a pass the scheduler does not track
            vertex_batch();
            fragment_job(rng() % image_count);
            ++frag_jobs;
            pending.NoteUnknown();
            wait_due = true;
            break;
        }
        case 5: { // an upload, copy or blit: the driver draws into the image
            outside(false);
            vertex_batch();
            fragment_job(rng() % image_count);
            ++frag_jobs;
            asked = true; // its barrier after the transfer
            break;
        }
        case 6: { // a clear outside a pass: a fragment job with no vertex job
            outside(false);
            asked = true; // its barrier before the clear
            fragment_only_batch();
            fragment_job(rng() % image_count);
            ++frag_jobs;
            asked = true; // its barrier after the clear
            break;
        }
        case 7: { // a buffer copy or query copy on slot 2; some ask for the wait themselves
            outside(true);
            if (rng() % 2) {
                asked = true;
            }
            slot2_batch();
            break;
        }
        default: { // a slot 2 job that reads one image: a download or a dispatch
            const std::uint32_t image = rng() % image_count;
            ++result.reads;
            if (pending.Pending(image)) {
                outside(true);
                if (!np149_rule) {
                    pending.Clear(); // Scheduler::Rp4FragmentWaited
                }
                asked = true; // its own barrier with every stage in the first scope
            } else {
                ++result.skips;
            }
            slot2_batch();
            for (const std::uint32_t job : writers[image]) {
                if (job >= covered) {
                    ++result.violations;
                    break;
                }
            }
            break;
        }
        }
    }
    return result;
}

int main() {
    Result fixed, old;
    std::mt19937 rng_fixed(151), rng_old(151);
    for (unsigned run = 0; run < 2000; ++run) {
        const Result a = Run(rng_fixed, false);
        fixed.reads += a.reads;
        fixed.skips += a.skips;
        fixed.violations += a.violations;
        const Result b = Run(rng_old, true);
        old.reads += b.reads;
        old.skips += b.skips;
        old.violations += b.violations;
    }
    std::printf("np151 reads %u skips %u violations %u\n", fixed.reads, fixed.skips,
                fixed.violations);
    std::printf("np149 reads %u skips %u violations %u\n", old.reads, old.skips, old.violations);
    // The np151 rule never lets a reader run before a fragment job that wrote its image, and
    // still lets some readers skip the wait. The np149 rule fails in this model.
    return fixed.violations == 0 && fixed.skips > 0 && old.violations > 0 ? 0 : 1;
}
"""


class PendingImagesWithDroppedWaits(unittest.TestCase):
    def test_model(self):
        src = Path(os.environ['EDEN_SRC']) / 'src'
        with tempfile.TemporaryDirectory() as folder:
            exe = str(Path(folder) / 'test')
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-O2', '-Wall',
                            '-Werror', '-fsanitize=undefined,address',
                            '-fno-sanitize-recover=undefined',
                            '-I', str(src), '-x', 'c++', '-', '-o', exe],
                           input=PROGRAM, text=True, check=True)
            out = subprocess.run([exe], check=True, capture_output=True, text=True).stdout
            print(out, end='')


if __name__ == '__main__':
    unittest.main()
