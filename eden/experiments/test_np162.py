#!/usr/bin/env python3
"""np162: np161's download staging buffers in CPU-cached memory, on the np138 release, as the
per-game setting rp4_dl_cached (or debug.eden.dl_cached=1).

Source checks against an Eden tree with np162 applied (EDEN_SRC, default ~/Developer/eden-rp4):
the setting is off by default, a cached download buffer is cleaned once when it is created, and
every CPU read of downloaded data in the texture cache, the buffer cache and the query cache is
preceded by an invalidate that runs after the GPU finished the copy (after runtime.Finish() on
the synchronous paths; after the fence on the asynchronous ones).

Run: EDEN_SRC=/path/to/eden python3 -I eden/experiments/test_np162.py
"""
import os
import re
import unittest

SRC = os.environ.get("EDEN_SRC", os.path.expanduser("~/Developer/eden-rp4"))
POOL = "src/video_core/renderer_vulkan/vk_staging_buffer_pool.cpp"
TCACHE = "src/video_core/texture_cache/texture_cache.h"
BCACHE = "src/video_core/buffer_cache/buffer_cache.h"
QCACHE = "src/video_core/renderer_vulkan/vk_query_cache.cpp"
HELPER = "src/video_core/rp4_invalidate_download.h"
SETTINGS = "src/common/settings.h"
ALLOC = "src/video_core/vulkan_common/vulkan_memory_allocator.cpp"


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


def finish_then_invalidate(text):
    """For each synchronous download (DownloadStagingBuffer without deferred, then Finish),
    return (line, ok) where ok means the statement after Finish() is an invalidate."""
    lines = text.splitlines()
    out = []
    for i, line in enumerate(lines):
        m = re.search(r"auto (\w+) = runtime\.DownloadStagingBuffer\(([^)]*)\);", line)
        if not m or "true" in m.group(2):
            continue
        name = m.group(1)
        for k in range(i + 1, min(i + 25, len(lines))):
            if "runtime.Finish();" in lines[k]:
                nxt = lines[k + 1].strip()
                out.append((i + 1, nxt == f"Rp4InvalidateDownload(runtime, {name});"))
                break
        else:
            out.append((i + 1, False))
    return out


class Source(unittest.TestCase):
    def test_off_by_default(self):
        self.assertIn('SwitchableSetting<bool> rp4_dl_cached{linkage, false, "rp4_dl_cached", Category::Renderer};',
                      read(SETTINGS))
        s = read(POOL)
        self.assertIn("rp4_dl_cached = Settings::values.rp4_dl_cached.GetValue() ||", s)
        self.assertIn('PropFlag("debug.eden.dl_cached", false)', s)

    def test_cached_type_is_not_coherent(self):
        b = body(read(ALLOC), "u32 MemoryAllocator::CachedNonCoherentTypes() const")
        self.assertIn("!(f & VK_MEMORY_PROPERTY_HOST_COHERENT_BIT)", b)
        self.assertIn("usage == MemoryUsage::CachedNonCoherent ? CachedNonCoherentTypes()", read(ALLOC))

    def test_cached_only_for_downloads_and_cleaned_at_creation(self):
        b = body(read(POOL), "StagingBufferRef StagingBufferPool::CreateStagingBuffer")
        i = b.index("usage == MemoryUsage::Download && rp4_dl_cached")
        j = b.index("MemoryUsage::CachedNonCoherent", i)
        k = b.index("vmaInvalidateAllocation", j)
        self.assertLess(k, b.index("GetCache(usage)"))
        self.assertIn(".rp4_cached = rp4_cached", b)

    def test_helper_is_guarded(self):
        s = read(HELPER)
        self.assertIn("if constexpr (requires { runtime.Rp4InvalidateDownload(map); })", s)

    def test_sync_reads_invalidate_after_finish(self):
        for rel in (TCACHE, BCACHE):
            sites = finish_then_invalidate(read(rel))
            self.assertTrue(sites, rel)
            for line, ok in sites:
                self.assertTrue(ok, f"{rel}:{line}")

    def test_texture_async_pop_invalidates_every_buffer_first(self):
        b = body(read(TCACHE), "void TextureCache<P>::PopAsyncFlushes()")
        i = b.index("auto download_map = std::move(async_buffers.front());")
        inv = b.index("Rp4InvalidateDownload(runtime, download_buffer);", i)
        self.assertLess(inv, b.index("mapped_span", i))

    def test_buffer_async_pop_invalidates_first(self):
        b = body(read(BCACHE), "void BufferCache<P>::PopAsyncBuffers()")
        inv = b.index("Rp4InvalidateDownload(runtime, *async_buffer);")
        self.assertLess(inv, b.index("mapped_span"))

    def test_query_cache_invalidates_before_copy(self):
        s = read(QCACHE)
        i = s.index("Rp4InvalidateDownload(staging_ref);")
        self.assertLess(i, s.index("staging_ref.mapped_span", i))


if __name__ == "__main__":
    unittest.main()
