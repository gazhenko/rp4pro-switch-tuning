#!/usr/bin/env python3
"""np159: CPU-cached uniform ring (debug.eden.ubo_cached).

Two parts:
1. Source checks against an Eden tree with np159 applied (EDEN_SRC, default ~/Developer/eden-rp4).
2. A model of StagingBufferPool::GetUboStreamBuffer and TakePendingUboFlushRanges, written from
   the patched source, run on random request streams. It checks that a request never gets bytes
   that a submission the GPU has not finished may still read, and that every byte written for a
   submission lies in a range flushed before that submission. It also checks that the old wrap
   order (reset the iterators, then test region 0) fails the first check, so the model can see
   the bug the review found.

Run: EDEN_SRC=/path/to/eden python3 -I eden/experiments/test_np159.py
"""
import os
import random
import re
import unittest

SRC = os.environ.get("EDEN_SRC", os.path.expanduser("~/Developer/eden-rp4"))
POOL = "src/video_core/renderer_vulkan/vk_staging_buffer_pool.cpp"
SCHED = "src/video_core/renderer_vulkan/vk_scheduler.cpp"
ALLOC = "src/video_core/vulkan_common/vulkan_memory_allocator.cpp"
BCACHE = "src/video_core/renderer_vulkan/vk_buffer_cache.h"


def read(rel):
    with open(os.path.join(SRC, rel)) as f:
        return f.read()


def body(text, signature):
    i = text.index(signature)
    j = text.index("{", i)
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j:k + 1]
    raise AssertionError(signature)


class Source(unittest.TestCase):
    def test_off_by_default(self):
        s = read(POOL)
        self.assertIn('PropFlag("debug.eden.ubo_cached", false)', s)

    def test_only_uniform_binds_use_ring(self):
        s = read(BCACHE)
        self.assertEqual(s.count("RequestUniformCached"), 1)
        self.assertIn("staging_pool.RequestUniformCached(size)", body(s, "BindMappedUniformBuffer"))

    def test_non_coherent_cached_type(self):
        s = read(ALLOC)
        b = body(s, "u32 MemoryAllocator::CachedNonCoherentTypes() const")
        self.assertIn("VK_MEMORY_PROPERTY_HOST_CACHED_BIT", b)
        self.assertIn("!(f & VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)", b)
        self.assertIn("CachedNonCoherentTypes()", body(s, "MemoryAllocator::CreateBuffer"))

    def test_wrap_checks_region_zero_before_state_change(self):
        b = body(read(POOL), "StagingBufferRef StagingBufferPool::GetUboStreamBuffer(size_t size)")
        check = b.index("AreUboRegionsActive(0, UboRegion(size) + 1)")
        self.assertLess(check, b.index("ubo_iterator = 0;"))
        self.assertLess(check, b.index("std::fill"))
        self.assertLess(check, b.index("ubo_flush_wrapped = true"))

    def test_flush_before_submit(self):
        s = read(SCHED)
        f = s.index("ubo_flush_buf->FlushRange(")
        self.assertLess(f, s.index("master_semaphore->SubmitQueue(", f))
        take = s.index("TakePendingUboFlushRanges(")
        self.assertLess(take, s.index("RecordWithUploadBuffer(", take))

    def test_allocation_failure_falls_back(self):
        b = read(POOL)
        self.assertRegex(b, r"catch \(const vk::Exception& e\)")


TOTAL = 64 << 20
NUM_SYNCS = 16
REGION = TOTAL // NUM_SYNCS
ALIGN = 256


class Ring:
    """GetUboStreamBuffer and TakePendingUboFlushRanges as in np159."""

    def __init__(self, old_wrap=False):
        self.old_wrap = old_wrap
        self.it = self.used = self.free = 0
        self.ticks = [0] * NUM_SYNCS
        self.flush_begin = self.wrap_end = 0
        self.wrapped = self.all = False
        self.current_tick = 1
        self.gpu_tick = 0

    def region(self, x):
        return x // REGION

    def active(self, b, e):
        return any(self.gpu_tick < t for t in self.ticks[b:e])

    def request(self, size):
        if self.active(self.region(self.free) + 1, min(self.region(self.it + size) + 1, NUM_SYNCS)):
            return None
        if not self.old_wrap and self.it + size >= TOTAL and self.active(0, self.region(size) + 1):
            return None
        for r in range(self.region(self.used), self.region(self.it)):
            self.ticks[r] = self.current_tick
        self.used = self.it
        self.free = max(self.free, self.it + size)
        if self.it + size >= TOTAL:
            for r in range(self.region(self.used), NUM_SYNCS):
                self.ticks[r] = self.current_tick
            if self.wrapped:
                self.all = True
            else:
                self.wrapped = True
                self.wrap_end = self.it
            self.used = self.it = 0
            self.free = size
            if self.old_wrap and self.active(0, self.region(size) + 1):
                return None
        off = self.it
        self.it = -(-(self.it + size) // ALIGN) * ALIGN
        return off

    def take(self):
        ranges = []
        if self.all:
            ranges.append((0, TOTAL))
        elif self.wrapped:
            if self.wrap_end > self.flush_begin:
                ranges.append((self.flush_begin, self.wrap_end - self.flush_begin))
            if self.it > 0:
                ranges.append((0, self.it))
        elif self.it > self.flush_begin:
            ranges.append((self.flush_begin, self.it - self.flush_begin))
        self.flush_begin = self.it
        self.wrap_end = 0
        self.wrapped = self.all = False
        return ranges


SLOT = 256  # every ring offset is a multiple of this


def simulate(seed, old_wrap=False, submits=1500):
    rng = random.Random(seed)
    ring = Ring(old_wrap)
    # Tick of the last submission that used each 256-byte slot of the ring.
    busy = [0] * (TOTAL // SLOT)
    reuse_errors = flush_errors = fallbacks = wraps = 0
    stall = 0
    for _ in range(submits):
        pending = []
        for _ in range(rng.choice((10, 50, 200, 800))):
            size = rng.choice((16, 64, 256, 1024, 4096, 16384, 65536))
            before = ring.it
            off = ring.request(size)
            if off is None:
                fallbacks += 1
                continue
            if off < before:
                wraps += 1
            a, b = off // SLOT, -(-(off + size) // SLOT)
            if max(busy[a:b]) > ring.gpu_tick:
                reuse_errors += 1
            busy[a:b] = [ring.current_tick] * (b - a)
            pending.append((off, off + size))
        ranges = ring.take()
        for off, end in pending:
            if not any(r0 <= off and end <= r0 + n for r0, n in ranges):
                flush_errors += 1
        ring.current_tick += 1
        # The GPU finishes 0-6 submissions behind and now and then stops finishing anything
        # for 10-40 submissions, long enough for the ring to come round to work in flight.
        if stall:
            stall -= 1
        elif rng.random() < 0.03:
            stall = rng.randint(10, 40)
        else:
            lag = rng.choice((0, 1, 2, 3, 6))
            ring.gpu_tick = max(ring.gpu_tick, ring.current_tick - 1 - lag)
    return reuse_errors, flush_errors, fallbacks, wraps


class Model(unittest.TestCase):
    def test_np159_rules(self):
        totals = [0, 0, 0, 0]
        for seed in range(12):
            for i, v in enumerate(simulate(seed)):
                totals[i] += v
        reuse, flush, fallbacks, wraps = totals
        print(f"\nnp159: {wraps} wraps, {fallbacks} fallbacks, {reuse} reuse errors, {flush} flush errors")
        self.assertGreater(wraps, 100)
        self.assertGreater(fallbacks, 0)
        self.assertEqual(reuse, 0)
        self.assertEqual(flush, 0)

    def test_old_wrap_order_is_caught(self):
        reuse = sum(simulate(seed, old_wrap=True)[0] for seed in range(12))
        print(f"\nold wrap order: {reuse} reuse errors")
        self.assertGreater(reuse, 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
