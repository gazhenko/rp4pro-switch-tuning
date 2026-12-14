"""Check that a patched Eden source tree holds the np158 late image downloads and their guards.

EDEN_SRC points to the checkout root.

These are source checks: they show the option is off by default, off for OpenGL, and that each
guard a review asked for is in place. They do not run the texture cache.
"""
import os
from pathlib import Path
import re
import unittest

SRC = Path(os.environ["EDEN_SRC"]) / "src"
TC = (SRC / "video_core/texture_cache/texture_cache.h").read_text()
BASE = (SRC / "video_core/texture_cache/texture_cache_base.h").read_text()
IMAGE = (SRC / "video_core/texture_cache/image_base.h").read_text()


def body(name):
    """Text of the TextureCache<P> member function `name`."""
    start = TC.index(f"TextureCache<P>::{name}(")
    end = TC.find("\ntemplate <class P>", start)
    return TC[start:end if end != -1 else len(TC)]


class Np158(unittest.TestCase):
    def test_setting_is_off_by_default(self):
        settings = (SRC / "common/settings.h").read_text()
        self.assertIn('rp4_late_dl{linkage, false, "rp4_late_dl", Category::Renderer}', settings)

    def test_only_vulkan_has_late_downloads(self):
        vk = (SRC / "video_core/renderer_vulkan/vk_texture_cache.h").read_text()
        gl = (SRC / "video_core/renderer_opengl/gl_texture_cache.h").read_text()
        self.assertIn("RP4_LATE_DOWNLOADS = true", vk)
        self.assertIn("RP4_LATE_DOWNLOADS = false", gl)

    def test_option_gates_the_predicate(self):
        on = body("Rp4LateDownloadsOn")
        self.assertIn('PropFlag("debug.eden.late_dl", false)', on)
        self.assertIn("Settings::values.rp4_late_dl.GetValue()", on)
        apply = body("Rp4LateDownloadsApply")
        self.assertLess(apply.index("if (!Rp4LateDownloadsOn())"), apply.index("all_of"))

    def test_only_small_linear_images_read_back_every_frame(self):
        apply = body("Rp4LateDownloadsApply")
        for needle in ("if (!d.is_swizzle)", "image.info.type == ImageType::Linear",
                       "image.unswizzled_size_bytes <= RP4_LATE_DOWNLOAD_MAX_BYTES",
                       "frame_tick - image.rp4_download_frame <= 2",
                       "image.rp4_download_streak >= RP4_LATE_DOWNLOAD_STREAK",
                       "rp4_late_downloads.size() >= RP4_LATE_DOWNLOAD_LIMIT"):
            self.assertIn(needle, apply)
        self.assertIn("RP4_LATE_DOWNLOAD_MAX_BYTES = 1024 * 1024", BASE)
        self.assertIn("RP4_LATE_DOWNLOAD_STREAK = 30", BASE)
        self.assertIn("rp4_download_frame = ~u64{0}", IMAGE)

    def test_one_decision_for_fence_and_commit(self):
        has = body("HasUncommittedFlushes")
        self.assertIn("rp4_late_latched = Rp4LateDownloadsApply();", has)
        self.assertIn("!uncommitted_downloads.empty() && !rp4_late_latched", has)
        commit = body("CommitAsyncFlushes")
        self.assertIn("std::exchange(rp4_late_latched, false)", commit)
        # The latch is consumed before any early return, and nothing else decides the path.
        self.assertLess(commit.index("std::exchange(rp4_late_latched, false)"),
                        commit.index("return;"))
        self.assertNotIn("Rp4LateDownloadsApply()", commit)

    def test_late_commit_keeps_queues_in_step_and_reads_tick_after_recording(self):
        commit = body("CommitAsyncFlushes")
        late = commit[commit.index("if (rp4_late) {"):]
        late = late[:late.index("return;")]
        self.assertLess(late.index("image.DownloadMemory(download_map, copies);"),
                        late.index("late.tick = runtime.Rp4CurrentTick();"))
        self.assertIn("late.after_normal = rp4_normal_committed;", late)
        self.assertIn("committed_downloads.emplace_back();", late)
        self.assertIn("async_buffers.emplace_back(std::move(uncommitted_async_buffers));", late)

    def test_fence_bound_commits_are_counted_once_each_way(self):
        self.assertEqual(TC.count("++rp4_normal_committed;"), 1)
        self.assertEqual(TC.count("++rp4_normal_popped;"), 1)
        pop = body("PopAsyncFlushes")
        self.assertLess(pop.index("Rp4PopLateDownloads();"), pop.index("committed_downloads.empty()"))
        self.assertLess(pop.index("++rp4_normal_popped;"), pop.rindex("Rp4PopLateDownloads();"))

    def test_late_write_waits_for_the_gpu_and_for_older_commits(self):
        pop = body("Rp4PopLateDownloads")
        self.assertIn("rp4_normal_popped >= rp4_late_downloads.front().after_normal", pop)
        self.assertIn("runtime.Rp4IsFree(rp4_late_downloads.front().tick)", pop)
        self.assertIn("!item.dead && gpu_memory", pop)
        self.assertIn("late.memory == static_cast<const void*>(gpu_memory)", pop)
        # A skipped item still moves the offset back.
        self.assertLess(pop.index("buffer.offset -= item.size;"), pop.index("!item.dead"))
        vk = (SRC / "video_core/renderer_vulkan/vk_texture_cache.cpp").read_text()
        is_free = vk[vk.index("TextureCacheRuntime::Rp4IsFree"):]
        is_free = is_free[:is_free.index("\n}\n")]
        self.assertIn("scheduler.GetMasterSemaphore().Refresh();", is_free)

    def test_pending_writes_are_dropped_when_they_would_be_wrong(self):
        self.assertIn("Rp4CancelLateDownloads(image_id, Rp4Cancel::GuestWrite);", body("WriteMemory"))
        self.assertIn("Rp4CancelLateDownloads(image_id, Rp4Cancel::DirectDownload);",
                      body("DownloadMemory"))
        unmap = body("UnmapGPUMemory")
        self.assertIn("Rp4CancelLateDownloads(id, Rp4Cancel::Unmapped);", unmap)
        self.assertIn("Rp4DropQueuedDownloads(id);", unmap)
        delete = body("DeleteImage")
        self.assertIn("Rp4CancelLateDownloads(image_id, Rp4Cancel::Deleted);", delete)
        self.assertIn("Rp4DropQueuedDownloads(image_id);", delete)
        # Both come before the slot is read or erased.
        self.assertLess(delete.index("Rp4DropQueuedDownloads(image_id);"),
                        delete.index("slot_images[image_id]"))
        drop = body("Rp4DropQueuedDownloads")
        self.assertTrue(re.search(r"d\.is_swizzle && d\.object_id == image_id", drop))


if __name__ == "__main__":
    unittest.main()
