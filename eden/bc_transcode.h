// SPDX-License-Identifier: GPL-3.0-or-later
// rp4-tuning: transcode BCn textures to ETC2 / EAC on GPUs without BCn (Mali-G77 and other Mali parts).
//
// Without BCn support, Eden decodes BC1/2/3/7 to RGBA8 (4 bytes per texel, 4-8x the size of the BC data),
// BC4 to R8 and BC5 to RG8. Sampling those costs memory bandwidth on bandwidth-starved mobile GPUs. This
// path decodes as before and then re-encodes with etcpak to formats the GPU samples natively:
//   BC1/BC2/BC3/BC7 (UNORM/SRGB) -> ETC2 RGBA8 (EAC alpha), 1 byte per texel
//   BC4_UNORM                    -> EAC R11, 0.5 byte per texel
//   BC5_UNORM                    -> EAC RG11, 1 byte per texel
// Signed BC4/BC5 and BC6H keep the existing uncompressed path.
//
// Android property debug.eden.bc2etc: 1 = on, 0 = off (default: on when the device lacks BCn and has ETC2).

#pragma once

#include <span>
#include "common/common_types.h"
#include "video_core/surface.h"
#include "video_core/texture_cache/types.h"

namespace VideoCommon {

enum class BcTranscodeTarget { None, Etc2Rgba, EacR, EacRg };

/// Called once by the renderer: whether the device lacks BCn and supports ETC2/EAC.
void SetBcTranscodeSupported(bool supported);

/// Target format family for a BCn format, or None when it keeps the uncompressed path.
[[nodiscard]] BcTranscodeTarget GetBcTranscodeTarget(VideoCore::Surface::PixelFormat format);

/// Bytes per 4x4 block of the target (8 or 16).
[[nodiscard]] u32 BcTranscodeBlockBytes(BcTranscodeTarget target);

/// Decode one copy (all layers / slices) of BCn data and re-encode it to the target.
/// Updates copy.buffer_size, buffer_row_length and buffer_image_height for the compressed output
/// and returns the number of bytes written to output.
u32 TranscodeBCn(std::span<const u8> input, std::span<u8> output, BufferImageCopy& copy,
                 VideoCore::Surface::PixelFormat format);

} // namespace VideoCommon
