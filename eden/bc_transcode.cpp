// SPDX-License-Identifier: GPL-3.0-or-later
// rp4-tuning: BCn -> ETC2 / EAC transcoding, see bc_transcode.h.

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstring>
#include <vector>

#ifdef __ANDROID__
#include <sys/system_properties.h>
#endif

#include "common/logging.h"
#include "video_core/texture_cache/bc_transcode.h"
#include "video_core/texture_cache/decode_bc.h"

#include "ProcessRGB.hpp" // etcpak

namespace VideoCommon {

using VideoCore::Surface::PixelFormat;

namespace {

std::atomic<bool> g_supported{false};

bool PropertyEnabled() {
    static const bool enabled = [] {
#ifdef __ANDROID__
        char v[PROP_VALUE_MAX] = {};
        if (__system_property_get("debug.eden.bc2etc", v) > 0) {
            return v[0] != '0';
        }
#endif
        return true;
    }();
    return enabled;
}

struct Stats {
    std::atomic<u64> in_bytes{0}, out_bytes{0}, rgba_bytes{0}, ns{0}, count{0};
};
Stats g_stats;

} // Anonymous namespace

void SetBcTranscodeSupported(bool supported) {
    g_supported = supported;
    LOG_INFO(Render_Vulkan, "rp4: BCn -> ETC2/EAC transcoding {} (device support {}, debug.eden.bc2etc {})",
             supported && PropertyEnabled() ? "on" : "off", supported, PropertyEnabled());
}

BcTranscodeTarget GetBcTranscodeTarget(PixelFormat format) {
    if (!g_supported.load(std::memory_order_relaxed) || !PropertyEnabled()) {
        return BcTranscodeTarget::None;
    }
    switch (format) {
    case PixelFormat::BC1_RGBA_UNORM:
    case PixelFormat::BC1_RGBA_SRGB:
    case PixelFormat::BC2_UNORM:
    case PixelFormat::BC2_SRGB:
    case PixelFormat::BC3_UNORM:
    case PixelFormat::BC3_SRGB:
    case PixelFormat::BC7_UNORM:
    case PixelFormat::BC7_SRGB:
        return BcTranscodeTarget::Etc2Rgba;
    case PixelFormat::BC4_UNORM:
        return BcTranscodeTarget::EacR;
    case PixelFormat::BC5_UNORM:
        return BcTranscodeTarget::EacRg;
    default:
        return BcTranscodeTarget::None;
    }
}

u32 BcTranscodeBlockBytes(BcTranscodeTarget target) {
    return target == BcTranscodeTarget::EacR ? 8 : 16;
}

u32 TranscodeBCn(std::span<const u8> input, std::span<u8> output, BufferImageCopy& copy,
                 PixelFormat format) {
    const auto t0 = std::chrono::steady_clock::now();
    const BcTranscodeTarget target = GetBcTranscodeTarget(format);
    const u32 w = copy.image_extent.width;
    const u32 h = copy.image_extent.height;
    const u32 planes = copy.image_subresource.num_layers * copy.image_extent.depth;
    const u32 bpp = ConvertedBytesPerBlock(format); // decoded bytes per texel: 4, 1 (BC4) or 2 (BC5)

    // 1. Decode with Eden's decoder (layers stacked vertically, pitch w * bpp).
    thread_local std::vector<u8> decoded;
    decoded.resize(static_cast<size_t>(w) * h * planes * bpp);
    DecompressBCn(input, decoded, copy, format);

    // 2. Re-encode each plane, padded to whole 4x4 blocks (edge texels replicated).
    const u32 w4 = (w + 3) & ~3u;
    const u32 h4 = (h + 3) & ~3u;
    const u32 block_bytes = BcTranscodeBlockBytes(target);
    const u32 plane_out = (w4 / 4) * (h4 / 4) * block_bytes;
    thread_local std::vector<u32> bgra;
    bgra.resize(static_cast<size_t>(w4) * h4);
    u8* out = output.data();
    for (u32 p = 0; p < planes; ++p) {
        const u8* plane = decoded.data() + static_cast<size_t>(p) * w * h * bpp;
        for (u32 y = 0; y < h4; ++y) {
            const u8* row = plane + static_cast<size_t>(std::min(y, h - 1)) * w * bpp;
            u32* dst = bgra.data() + static_cast<size_t>(y) * w4;
            for (u32 x = 0; x < w4; ++x) {
                const u8* t = row + static_cast<size_t>(std::min(x, w - 1)) * bpp;
                // etcpak reads B in byte 0, G in byte 1, R in byte 2, A in byte 3.
                switch (bpp) {
                case 4:
                    dst[x] = u32(t[2]) | (u32(t[1]) << 8) | (u32(t[0]) << 16) | (u32(t[3]) << 24);
                    break;
                case 2:
                    dst[x] = (u32(t[1]) << 8) | (u32(t[0]) << 16) | 0xff000000u;
                    break;
                default:
                    dst[x] = (u32(t[0]) << 16) | 0xff000000u;
                    break;
                }
            }
        }
        auto* dst64 = reinterpret_cast<uint64_t*>(out);
        const u32 blocks = (w4 / 4) * (h4 / 4);
        switch (target) {
        case BcTranscodeTarget::Etc2Rgba:
            CompressEtc2Rgba(bgra.data(), dst64, blocks, w4, true);
            break;
        case BcTranscodeTarget::EacR:
            CompressEacR(bgra.data(), dst64, blocks, w4);
            break;
        case BcTranscodeTarget::EacRg:
            CompressEacRg(bgra.data(), dst64, blocks, w4);
            break;
        case BcTranscodeTarget::None:
            break;
        }
        out += plane_out;
    }

    const u32 written = plane_out * planes;
    copy.buffer_size = written;
    copy.buffer_row_length = w4;
    copy.buffer_image_height = h4;

    const auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(
                        std::chrono::steady_clock::now() - t0)
                        .count();
    const u64 prev_out = g_stats.out_bytes.fetch_add(written);
    g_stats.rgba_bytes += decoded.size();
    g_stats.ns += static_cast<u64>(ns);
    g_stats.count++;
    if ((prev_out >> 25) != ((prev_out + written) >> 25)) { // every 32 MB of output
        LOG_INFO(Render_Vulkan,
                 "rp4: BCn->ETC2/EAC {} copies, {:.1f} MB out vs {:.1f} MB uncompressed, {:.0f} ms",
                 g_stats.count.load(), g_stats.out_bytes.load() / 1e6,
                 g_stats.rgba_bytes.load() / 1e6, g_stats.ns.load() / 1e6);
    }
    return written;
}

} // namespace VideoCommon
