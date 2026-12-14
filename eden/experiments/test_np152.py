"""Check the np152 rules for the pending image record against a model of the driver.

The model keeps what np149's test left out: the driver hands a requested wait on fragment
work to the next batch, and a batch with a fragment job and no vertex job (a pass that only
clears) drops it. It also has what np151's test left out: a dispatch with no work, for which
the driver makes no job, and a deferred clear written out without the usual request. np152
empties the record only after a dispatch that waits and is not empty, and counts every image
as pending after any work that may draw into an image the scheduler does not track. The same
streams run with np149's and np151's rules to show the model finds their holes.

EDEN_SRC points to the checkout root. Set CXX to override the compiler.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROGRAM = r"""
#include <array>
#include <cstddef>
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

// One random command stream under the rules of build 149, 151 or 152.
// 149: empty the record whenever the wait barrier is recorded and trust transfers' own barriers.
// 151: empty it when a reader that waits records its own barrier; other work outside a pass
//      that may draw into an image makes every image pending.
// 152: as 151, but only a dispatch that is not empty empties it, and a deferred clear written
//      out on its own also makes every image pending.
static Result Run(std::mt19937& rng, int build) {
    const bool np149_rule = build == 149;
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
        switch (rng() % 16) {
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
        case 8: { // a deferred clear written out on its own: no request, no vertex job
            if (build >= 152) {
                pending.NoteUnknown();
            }
            asked = true; // its barrier before the clear
            fragment_only_batch();
            fragment_job(rng() % image_count);
            ++frag_jobs;
            asked = true; // its barrier after the clear
            break;
        }
        case 9: { // a dispatch with no work that reads one image: the driver makes no job
            if (pending.Pending(rng() % image_count)) {
                outside(true);
                if (build == 151) {
                    pending.Clear();
                }
                asked = true;
            }
            break;
        }
        default: { // a slot 2 job that reads one image: a download or a dispatch
            const std::uint32_t image = rng() % image_count;
            const bool dispatch = rng() % 4 != 0;
            ++result.reads;
            if (pending.Pending(image)) {
                outside(true);
                if (build == 151 || (build >= 152 && dispatch)) {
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
    constexpr std::array<int, 3> builds{152, 151, 149};
    std::array<Result, 3> total;
    for (std::size_t b = 0; b < builds.size(); ++b) {
        std::mt19937 rng(152);
        for (unsigned run = 0; run < 2000; ++run) {
            const Result r = Run(rng, builds[b]);
            total[b].reads += r.reads;
            total[b].skips += r.skips;
            total[b].violations += r.violations;
        }
        std::printf("np%d reads %u skips %u violations %u\n", builds[b], total[b].reads,
                    total[b].skips, total[b].violations);
    }
    // The np152 rules never let a reader run before a fragment job that wrote its image, and
    // still let some readers skip the wait. The np151 and np149 rules fail in this model.
    return total[0].violations == 0 && total[0].skips > 0 && total[1].violations > 0 &&
                   total[2].violations > 0
               ? 0
               : 1;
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
