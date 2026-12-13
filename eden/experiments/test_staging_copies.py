"""Check np88 staging offsets, destination bytes and barrier order with a mock GPU.

Set VULKAN_INCLUDE to a directory with vulkan/ and vk_video/ if the
Vulkan headers are outside the Android NDK and system include directories.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


def vulkan_include():
    if os.environ.get('VULKAN_INCLUDE'):
        return Path(os.environ['VULKAN_INCLUDE'])
    sdk = Path(os.environ.get('ANDROID_HOME', Path.home() / 'Library/Android/sdk'))
    roots = [Path(os.environ['ANDROID_NDK_HOME'])] if 'ANDROID_NDK_HOME' in os.environ else []
    roots.extend(sorted((sdk / 'ndk').glob('*'), reverse=True))
    for base in roots:
        for h in base.glob('toolchains/llvm/prebuilt/*/sysroot/usr/include/vulkan/vulkan_core.h'):
            return h.parents[1]
    return None


class StagingCopies(unittest.TestCase):
    def test_copy_ranges(self):
        patch = Path(__file__).with_name('np88.patch').read_text()
        start = patch.index('+bool Image::Rp4BatchDownloads(')
        block = patch[start:].split('\n+}', 1)[0] + '\n+}'
        self.assertTrue(all(line.startswith('+') for line in block.splitlines()))
        function = '\n'.join(line[1:] for line in block.splitlines())
        program = MOCK.replace('// GROUP_FUNCTION', function)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            headers = vulkan_include()
            if headers:
                for folder in ('vulkan', 'vk_video'):
                    (root / folder).symlink_to(headers / folder, target_is_directory=True)
            binary = root / 'test'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-x', 'c++', '-I', d,
                            '-o', str(binary), '-'], input=program, text=True, check=True)
            subprocess.run([str(binary)], check=True)
            subprocess.run([str(binary), 'off'], check=True)


MOCK = r"""

#define VK_USE_64_BIT_PTR_DEFINES 0
#include <vulkan/vulkan_core.h>
#include <algorithm>
#include <cassert>
#include <vector>
#include <cstdint>
#include <span>
#include <optional>
#include <array>
#include <utility>
#include <functional>
using u32 = uint32_t;
bool group_option = true;
// Simulate the copy regions, image state and scheduler. Use real Vulkan structures.
namespace Common {
size_t AlignUp(size_t a, size_t b) { return ((a + b - 1) / b) * b; }
namespace Rp4Trace {
enum class Ev : unsigned short {};
void Instant(Ev, u32) {}
bool PropFlag(const char *, bool) { return group_option; }
} // namespace Rp4Trace
} // namespace Common
enum class MemoryUsage { Download, Upload };
enum class ImageType { e2D, Linear, e3D };
struct StagingBufferRef {
    VkBuffer buffer;
    VkDeviceSize offset;
    std::span<unsigned char> mapped_span;
    MemoryUsage usage;
};
struct Info {
    int num_samples = 1;
    struct Levels {
        int levels = 1, layers = 1;
    } resources;
    ImageType type = ImageType::e2D;
    u32 pitch = 512;
    size_t bytes = 0;
};
struct Part {
    size_t buffer_offset;
    size_t buffer_size;
};
namespace VideoCommon {
std::array<Part, 1> FullDownloadCopies(Info i) { return {Part{0, i.bytes}}; }
} // namespace VideoCommon
std::array<VkBufferImageCopy, 1> TransformBufferImageCopies(std::span<const Part> p, size_t offset,
                                                            VkImageAspectFlags aspect) {
    VkBufferImageCopy r{};
    r.bufferOffset = offset;
    r.imageExtent.width = p[0].buffer_size;
    r.imageSubresource.aspectMask = aspect;
    return {r};
}
std::vector<unsigned char> dst(32768, 0xaa);
std::vector<std::pair<VkImage, size_t>> copied;
std::vector<VkImage> expected;
size_t unique = 0;
int barriers = 0;
namespace vk {
struct CommandBuffer {
    void PipelineBarrier(VkPipelineStageFlags from, VkPipelineStageFlags to, int,
                         const VkMemoryBarrier *mem, std::nullptr_t,
                         std::span<const VkImageMemoryBarrier> img) {
        bool first = barriers == 0;
        assert(barriers < 2 && img.size() == unique);
        assert(from ==
               (first ? VK_PIPELINE_STAGE_ALL_COMMANDS_BIT : VK_PIPELINE_STAGE_TRANSFER_BIT));
        assert(to == (first ? VK_PIPELINE_STAGE_TRANSFER_BIT : VK_PIPELINE_STAGE_ALL_COMMANDS_BIT));
        if (first)
            assert(!mem && copied.empty());
        else
            assert(mem && mem->srcAccessMask == VK_ACCESS_MEMORY_WRITE_BIT &&
                   mem->dstAccessMask == (VK_ACCESS_MEMORY_READ_BIT | VK_ACCESS_MEMORY_WRITE_BIT) &&
                   copied.size() == expected.size());
        size_t i = 0;
        for (auto b : img) {
            assert(b.image == expected.at(i++));
            assert(b.oldLayout ==
                   (first ? VK_IMAGE_LAYOUT_GENERAL : VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL));
            assert(b.newLayout ==
                   (first ? VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL : VK_IMAGE_LAYOUT_GENERAL));
            assert(b.srcAccessMask == (first ? VK_ACCESS_MEMORY_WRITE_BIT : 0));
            assert(b.dstAccessMask ==
                   (first ? VK_ACCESS_TRANSFER_READ_BIT : VK_ACCESS_MEMORY_WRITE_BIT));
            assert(b.subresourceRange.aspectMask == VK_IMAGE_ASPECT_COLOR_BIT);
        }
        ++barriers;
    }
    void PipelineBarrier(VkPipelineStageFlags a, VkPipelineStageFlags b, int d,
                         const VkMemoryBarrier &m, std::nullptr_t,
                         std::span<const VkImageMemoryBarrier> i) {
        PipelineBarrier(a, b, d, &m, nullptr, i);
    }
    void CopyImageToBuffer(VkImage i, VkImageLayout layout, VkBuffer buffer,
                           const VkBufferImageCopy &r) {
        assert(barriers == 1 && buffer == 3 && layout == VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL);
        assert(r.imageSubresource.aspectMask == VK_IMAGE_ASPECT_COLOR_BIT);
        copied.emplace_back(i, r.bufferOffset);
        for (size_t j = 0; j < r.imageExtent.width; j++)
            dst.at(r.bufferOffset + j) = (j + 13 * i) & 255;
    }
};
} // namespace vk
int clears = 0, closed = 0;
struct Queue {
    std::function<void(vk::CommandBuffer)> work;
    void RequestOutsideRenderPassOperationContext() {
        assert(clears == expected.size());
        ++closed;
    }
    template <typename F> void Record(F f) {
        assert(closed == 1);
        work = std::move(f);
    }
};
struct Image {
    Queue *scheduler;
    std::optional<VkImage> original_image;
    bool scaled = false;
    Info info;
    u32 aspect_mask = VK_IMAGE_ASPECT_COLOR_BIT;
    size_t unswizzled_size_bytes = 0;
    bool IsRescaled() const { return scaled; }
    void Rp4FlushDeferredClear() {
        assert(!closed);
        ++clears;
    }
    static bool Rp4BatchDownloads(StagingBufferRef &, std::span<Image *const>);
};

// GROUP_FUNCTION

int main(int argc, char **) {
    group_option = argc == 1;
    int cases = 0;
    // Exercise both ends of the accepted range, and single and oversized groups.
    for (int count = 1; count <= 17; count++)
        for (int variant = 0; variant < 17; variant++) {
            Queue queue, other;
            expected.clear();
            copied.clear();
            barriers = closed = clears = 0;
            std::fill(dst.begin(), dst.end(), 0xaa);
            auto ref = dst;
            StagingBufferRef map{3, 64, dst, MemoryUsage::Download};
            std::vector<Image> images(count);
            std::vector<Image *> sources;
            std::vector<std::pair<VkImage, size_t>> order;
            size_t end = 64;
            for (int i = 0; i < count; i++) {
                auto &s = images[i];
                s.scheduler = &queue;
                s.original_image = 100 + i;
                expected.push_back(*s.original_image);
                order.emplace_back(*s.original_image, end);
                s.unswizzled_size_bytes = s.info.bytes = 1 + (i * 247 % 1500);
                for (size_t j = 0; j < s.info.bytes; j++)
                    ref.at(end + j) = (j + 13 * (*s.original_image)) & 255;
                end += Common::AlignUp(s.info.bytes, 64);
                sources.push_back(&s);
            }
            Image &last = images.back();
            unique = count;
            // Cases 8, 9 and 16 are supported layouts with linear or repeated sources.
            switch (variant) {
            case 1:
                last.scheduler = &other;
                break;
            case 2:
                last.original_image.reset();
                break;
            case 3:
                last.scaled = true;
                break;
            case 4:
                last.info.num_samples = 4;
                break;
            case 5:
                last.aspect_mask = VK_IMAGE_ASPECT_DEPTH_BIT;
                break;
            case 6:
                last.info.resources.levels = 2;
                break;
            case 7:
                last.info.resources.layers = 2;
                break;
            case 8:
                last.info.type = ImageType::Linear;
                break;
            case 9:
                last.original_image = images.front().original_image;
                order.back().first = expected.front();
                last.info.bytes = last.unswizzled_size_bytes = 1;
                end = order.back().second + 64;
                std::fill(ref.begin() + order.back().second, ref.end(), 0xaa);
                ref.at(order.back().second) = (13 * expected.front()) & 255;
                if (count > 1)
                    --unique;
                break;
            case 10:
                map.mapped_span = map.mapped_span.first(end - 1);
                break;
            case 11:
                last.unswizzled_size_bytes++;
                break;
            case 12:
                map.usage = MemoryUsage::Upload;
                break;
            case 13:
                last.unswizzled_size_bytes = last.info.bytes = 0;
                break;
            case 14:
                last.scheduler = nullptr;
                break;
            case 15:
                last.info.type = ImageType::e3D;
                break;
            case 16:
                for (int i = 0; i < count; ++i) {
                    images[i].original_image = 100;
                    images[i].info.bytes = images[i].unswizzled_size_bytes = 1;
                    order[i] = {100, 64u * (i + 1)};
                }
                end = 64 * (count + 1);
                std::fill(ref.begin(), ref.end(), 0xaa);
                for (int i = 0; i < count; i++)
                    ref[64 * (i + 1)] = (13 * 100) & 255;
                unique = 1;
                break;
            }
            bool ok = Image::Rp4BatchDownloads(map, sources);
            assert(ok ==
                   (group_option && (!variant || variant == 8 || variant == 9 || variant == 16) &&
                    count >= 2 && count <= 16));
            if (ok) {
                assert(queue.work && !barriers && map.offset == end && clears == count);
                // Execute after dropping the inputs to check that commands own their data.
                images.clear();
                sources.clear();
                queue.work(vk::CommandBuffer{});
                assert(barriers == 2 && copied == order && dst == ref);
            } else
                assert(!clears && !closed && !barriers && !queue.work && map.offset == 64 &&
                       copied.empty());
            ++cases;
        }
    assert(cases == 289);
}
"""


if __name__ == '__main__':
    unittest.main()
