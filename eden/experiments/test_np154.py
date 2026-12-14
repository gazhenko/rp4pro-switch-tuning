"""Check the np154 experiment's removal of repeated image downloads in a patched Eden source tree.

EDEN_SRC points to the checkout root. Set CXX to override the compiler.

The first part checks Rp4RepeatedDownloads against a plain reference on fixed and random
queues. The second part models what the texture cache does with a queue: at a commit every
image download copies the image's pixels as they are then into one staging buffer, one after
the other, and later the entries are written to guest memory last to first, each at the offset
found by walking the sizes back. It checks that guest memory ends up the same with and without
the repeats, and that the offsets still match.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROGRAM = r"""
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <map>
#include <random>
#include <set>
#include <vector>
#include "video_core/texture_cache/rp4_download_once.h"

struct Download {
    bool is_swizzle;
    std::size_t async_buffer_id;
    std::uint32_t object_id;
    bool operator==(const Download&) const = default;
};
using Queue = std::vector<Download>;

// Reference: the same result written the obvious way.
static Queue Reference(const Queue& in, long& queued, long& repeats) {
    std::set<std::uint32_t> seen;
    Queue out;
    queued = repeats = 0;
    for (const Download& d : in) {
        if (!d.is_swizzle) {
            out.push_back(d);
            continue;
        }
        ++queued;
        if (!seen.insert(d.object_id).second) {
            ++repeats;
            continue;
        }
        out.push_back(d);
    }
    return out;
}

// The texture cache's commit and pop for the image downloads of one queue. Image `id` has
// `64 * (id + 1)` bytes at guest address `1000 * id`; its pixels at the commit are `version[id]`.
// Returns what guest memory holds afterwards, as {address, version}.
static std::map<std::uint32_t, std::uint32_t> CommitAndPop(const Queue& queue,
                                                          const std::vector<std::uint32_t>& version,
                                                          std::size_t& staging_bytes) {
    const auto size = [](std::uint32_t id) { return std::size_t{64} * (id + 1); };
    std::size_t total = 0;
    for (const Download& d : queue) {
        if (d.is_swizzle) {
            total += size(d.object_id);
        }
    }
    staging_bytes = total;
    std::vector<std::int64_t> staging(total, -1); // version by byte
    std::size_t offset = 0;
    std::vector<std::size_t> starts;
    for (const Download& d : queue) {
        if (d.is_swizzle) {
            for (std::size_t b = 0; b < size(d.object_id); ++b) {
                staging[offset + b] = version[d.object_id];
            }
            starts.push_back(offset);
            offset += size(d.object_id);
        }
    }
    assert(offset == total);
    std::map<std::uint32_t, std::uint32_t> guest;
    for (std::size_t i = queue.size(); i > 0; --i) {
        const Download& d = queue[i - 1];
        if (!d.is_swizzle) {
            continue;
        }
        offset -= size(d.object_id);
        assert(offset == starts.back());
        starts.pop_back();
        for (std::size_t b = 0; b < size(d.object_id); ++b) {
            assert(staging[offset + b] == version[d.object_id]);
        }
        guest[1000 * d.object_id] = version[d.object_id];
    }
    assert(offset == 0 && starts.empty());
    return guest;
}

int main() {
    using VideoCommon::Rp4RepeatedDownloads;
    {
        const Queue queue{{true, 0, 5}, {false, 0, 5}, {true, 0, 7}, {true, 0, 5},
                          {false, 1, 9}, {true, 0, 7}, {true, 0, 5}};
        Queue counted = queue;
        auto result = Rp4RepeatedDownloads(counted, false);
        assert(result.first == 5 && result.second == 3);
        assert(counted == queue); // counting changes nothing
        Queue dropped = queue;
        result = Rp4RepeatedDownloads(dropped, true);
        assert(result.first == 5 && result.second == 3);
        // Buffer downloads stay even when they share an id with an image; order is kept.
        const Queue expected{{true, 0, 5}, {false, 0, 5}, {true, 0, 7}, {false, 1, 9}};
        assert(dropped == expected);
        result = Rp4RepeatedDownloads(dropped, true);
        assert(result.first == 2 && result.second == 0 && dropped == expected);
    }
    {
        Queue empty;
        const auto result = Rp4RepeatedDownloads(empty, true);
        assert(result.first == 0 && result.second == 0 && empty.empty());
    }
    std::mt19937 rng(20261214);
    long total_queued = 0, total_repeats = 0, bytes_all = 0, bytes_once = 0;
    for (int round = 0; round < 20000; ++round) {
        Queue queue;
        const std::uint32_t images = 1 + rng() % 6;
        const int length = rng() % 12;
        for (int i = 0; i < length; ++i) {
            queue.push_back({rng() % 4 != 0, rng() % 3, static_cast<std::uint32_t>(rng() % images)});
        }
        long queued, repeats;
        const Queue expected = Reference(queue, queued, repeats);
        Queue counted = queue;
        auto result = Rp4RepeatedDownloads(counted, false);
        assert(result.first == queued && result.second == repeats && counted == queue);
        Queue dropped = queue;
        result = Rp4RepeatedDownloads(dropped, true);
        assert(result.first == queued && result.second == repeats && dropped == expected);

        std::vector<std::uint32_t> version(images);
        for (auto& v : version) {
            v = rng();
        }
        std::size_t all, once;
        const auto guest_all = CommitAndPop(queue, version, all);
        const auto guest_once = CommitAndPop(dropped, version, once);
        assert(guest_all == guest_once);
        assert(once <= all);
        total_queued += queued;
        total_repeats += repeats;
        bytes_all += static_cast<long>(all);
        bytes_once += static_cast<long>(once);
    }
    std::printf("queues 20000 image downloads %ld repeats %ld staging bytes %ld -> %ld\n",
                total_queued, total_repeats, bytes_all, bytes_once);
    assert(total_repeats > 0);
    return 0;
}
"""


class RepeatedDownloads(unittest.TestCase):
    def test_model(self):
        src = Path(os.environ['EDEN_SRC']) / 'src'
        compiler = os.environ.get('CXX', 'c++')
        with tempfile.TemporaryDirectory() as tmp:
            program = Path(tmp) / 'test.cpp'
            binary = Path(tmp) / 'test'
            program.write_text(PROGRAM)
            subprocess.run([compiler, '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                            f'-I{src}', str(program), '-o', str(binary)], check=True)
            out = subprocess.run([str(binary)], check=True, capture_output=True, text=True).stdout
            print(out.strip())

    def test_the_cache_uses_it_before_sizing_the_staging_buffer(self):
        text = (Path(os.environ['EDEN_SRC']) /
                'src/video_core/texture_cache/texture_cache.h').read_text()
        start = text.index('void TextureCache<P>::CommitAsyncFlushes()')
        body = text[start:text.index('void TextureCache<P>::PopAsyncFlushes()', start)]
        call = body.index('Rp4RepeatedDownloads(download_ids, rp4_once)')
        self.assertLess(call, body.index('size_t total_size_bytes = 0;'))
        self.assertLess(body.index('size_t total_size_bytes = 0;'),
                        body.index('committed_downloads.emplace_back(std::move(uncommitted_downloads));',
                                   call))
        self.assertIn('PropFlag("debug.eden.dlonce", false)', body)


if __name__ == '__main__':
    unittest.main()
