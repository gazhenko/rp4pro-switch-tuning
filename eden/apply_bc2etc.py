#!/usr/bin/env python3
"""Apply the rp4 BCn -> ETC2/EAC transcode patch to an Eden v0.2.1 tree: apply_bc2etc.py <eden root> <patch dir>"""
import os, shutil, sys
root, pdir = sys.argv[1], sys.argv[2]

def edit(rel, old, new, count=1):
    p = os.path.join(root, rel); s = open(p).read()
    assert s.count(old) >= 1, (rel, old[:60])
    s = s.replace(old, new, count); open(p, 'w').write(s)

tc = os.path.join(root, 'src/video_core/texture_cache')
for f in ('bc_transcode.h', 'bc_transcode.cpp'):
    shutil.copy(os.path.join(pdir, f), os.path.join(tc, f))

# Build: our files + etcpak (ProcessRGB, Tables, Dither) in video_core.
edit('src/video_core/CMakeLists.txt', '    texture_cache/decode_bc.cpp\n',
     '    texture_cache/decode_bc.cpp\n    texture_cache/bc_transcode.cpp\n    texture_cache/bc_transcode.h\n')
edit('src/video_core/CMakeLists.txt', 'target_include_directories(video_core PRIVATE ${FFmpeg_INCLUDE_DIR})\n',
     'target_include_directories(video_core PRIVATE ${FFmpeg_INCLUDE_DIR})\n'
     '# rp4-tuning: etcpak (BSD-3) for BCn -> ETC2/EAC transcoding\n'
     'set(ETCPAK_DIR ${PROJECT_SOURCE_DIR}/externals/etcpak)\n'
     'target_sources(video_core PRIVATE ${ETCPAK_DIR}/ProcessRGB.cpp ${ETCPAK_DIR}/Tables.cpp ${ETCPAK_DIR}/Dither.cpp)\n'
     'target_include_directories(video_core PRIVATE ${ETCPAK_DIR})\n'
     'set_source_files_properties(${ETCPAK_DIR}/ProcessRGB.cpp ${ETCPAK_DIR}/Tables.cpp ${ETCPAK_DIR}/Dither.cpp\n'
     '    PROPERTIES COMPILE_OPTIONS "-w;-O3")\n')

# Device: ETC2 support query.
edit('src/video_core/vulkan_common/vulkan_device.h', '''    bool IsOptimalBcnSupported() const {
        return features.features.textureCompressionBC;
    }
''', '''    bool IsOptimalBcnSupported() const {
        return features.features.textureCompressionBC;
    }

    /// rp4-tuning: ETC2 / EAC sampled natively (BCn transcode target).
    bool IsEtc2Supported() const {
        return features.features.textureCompressionETC2;
    }
''')

# Renderer: tell the texture cache whether to transcode.
edit('src/video_core/renderer_vulkan/vk_texture_cache.cpp',
     '      render_pass_cache{render_pass_cache_}, resolution{Settings::values.resolution_info} {\n',
     '      render_pass_cache{render_pass_cache_}, resolution{Settings::values.resolution_info} {\n'
     '    VideoCommon::SetBcTranscodeSupported(!device.IsOptimalBcnSupported() && device.IsEtc2Supported());\n')
edit('src/video_core/renderer_vulkan/vk_texture_cache.cpp', '#include "video_core/texture_cache/formatter.h"\n',
     '#include "video_core/texture_cache/formatter.h"\n#include "video_core/texture_cache/bc_transcode.h"\n')

# Host format for transcoded BCn.
edit('src/video_core/renderer_vulkan/maxwell_to_vk.cpp', '#include "video_core/surface.h"\n',
     '#include "video_core/surface.h"\n#include "video_core/texture_cache/bc_transcode.h"\n')
edit('src/video_core/renderer_vulkan/maxwell_to_vk.cpp', '''    if (!device.IsOptimalBcnSupported() && VideoCore::Surface::IsPixelFormatBCn(pixel_format)) {
        if (pixel_format == PixelFormat::BC4_SNORM) {''', '''    if (!device.IsOptimalBcnSupported() && VideoCore::Surface::IsPixelFormatBCn(pixel_format)) {
        const auto bc_target = VideoCommon::GetBcTranscodeTarget(pixel_format);
        if (bc_target == VideoCommon::BcTranscodeTarget::Etc2Rgba) {
            tuple.format = is_srgb ? VK_FORMAT_ETC2_R8G8B8A8_SRGB_BLOCK : VK_FORMAT_ETC2_R8G8B8A8_UNORM_BLOCK;
        } else if (bc_target == VideoCommon::BcTranscodeTarget::EacR) {
            tuple.format = VK_FORMAT_EAC_R11_UNORM_BLOCK;
        } else if (bc_target == VideoCommon::BcTranscodeTarget::EacRg) {
            tuple.format = VK_FORMAT_EAC_R11G11_UNORM_BLOCK;
        } else if (pixel_format == PixelFormat::BC4_SNORM) {''')

# Sizes and upload layout.
u = 'src/video_core/texture_cache/util.cpp'
edit(u, '#include "video_core/textures/astc.h"\n',
     '#include "video_core/textures/astc.h"\n#include "video_core/texture_cache/bc_transcode.h"\n')
edit(u, '''    static constexpr Extent2D TILE_SIZE{1, 1};
    if (IsPixelFormatASTC(info.format) &&''', '''    static constexpr Extent2D TILE_SIZE{1, 1};
    if (const auto bc_target = GetBcTranscodeTarget(info.format); bc_target != BcTranscodeTarget::None) {
        const u32 block_bytes = BcTranscodeBlockBytes(bc_target);
        u32 output_size = 0;
        for (s32 i = 0; i < info.resources.levels; i++) {
            const auto mip_size = AdjustMipSize(info.size, i);
            const u32 blocks = Common::DivCeil(mip_size.width, 4U) * Common::DivCeil(mip_size.height, 4U);
            output_size += blocks * block_bytes * mip_size.depth * info.resources.layers;
        }
        return output_size;
    }
    if (IsPixelFormatASTC(info.format) &&''')
edit(u, '''        } else {
            DecompressBCn(input_offset, output.subspan(output_offset), copy, info.format);''', '''        } else if (GetBcTranscodeTarget(info.format) != BcTranscodeTarget::None) {
            // rp4-tuning: sets buffer_size / row length / image height for the compressed output.
            output_offset += TranscodeBCn(input_offset, output.subspan(output_offset), copy, info.format);
            continue;
        } else {
            DecompressBCn(input_offset, output.subspan(output_offset), copy, info.format);''')
# Device: query the transcode targets' format properties (otherwise IsFormatSupported asserts "Unimplemented format").
edit('src/video_core/vulkan_common/vulkan_device.cpp', '        VK_FORMAT_BC7_UNORM_BLOCK,\n        VK_FORMAT_D16_UNORM,\n',
     '        VK_FORMAT_BC7_UNORM_BLOCK,\n        // rp4-tuning: BCn transcode targets\n        VK_FORMAT_ETC2_R8G8B8A8_UNORM_BLOCK,\n'
     '        VK_FORMAT_ETC2_R8G8B8A8_SRGB_BLOCK,\n        VK_FORMAT_EAC_R11_UNORM_BLOCK,\n        VK_FORMAT_EAC_R11G11_UNORM_BLOCK,\n'
     '        VK_FORMAT_D16_UNORM,\n')
print('applied')
