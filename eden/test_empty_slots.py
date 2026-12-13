"""Compile Eden's output and vertex slot loops against small recording backends."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SRC = Path(os.environ['EDEN_SRC']) / 'src/video_core'


def run(code):
    with tempfile.TemporaryDirectory() as tmp:
        exe = str(Path(tmp) / 'slots')
        subprocess.run([os.getenv('CXX', 'c++'), '-std=c++20', '-O2', '-Wall', '-Werror',
                        '-x', 'c++', '-', '-o', exe], input=code, text=True, check=True)
        subprocess.run([exe], check=True, cwd=tmp)


class EmptySlots(unittest.TestCase):
    def test_output_types(self):
        src = (SRC / 'renderer_vulkan/vk_pipeline_cache.cpp').read_text()
        start = src.index('for (size_t i = 0; i < 8;', src.index('if (device.IsMoltenVK() || rp4_typed_outputs)'))
        end = src.index('\n        }', start)
        run(r"""
#include <cassert>
#include <cstddef>
using std::size_t;
namespace Tegra { enum class RenderTargetFormat { NONE, Color, Sint, Uint }; }
namespace Shader { enum class AttributeType { Unset, Float, SignedInt, UnsignedInt }; }
namespace VideoCore::Surface {
using F = Tegra::RenderTargetFormat;
int decodes = 0;
F PixelFormatFromRenderTargetFormat(F f) {
    ++decodes;
    assert(f != F::NONE);
    return f;
}
bool IsPixelFormatInteger(F f) { return f == F::Sint || f == F::Uint; }
bool IsPixelFormatSignedInteger(F f) { return f == F::Sint; }
}
int main() {
    struct { struct { unsigned color_formats[8]; } state; } key{{{0,1,2,0,3,2,0,3}}};
    using A = Shader::AttributeType;
    struct { A color_output_types[8]{}; } info;
""" + src[start:end] + r"""
    const A expected[]{A::Float, A::Float, A::SignedInt, A::Float, A::UnsignedInt,
                       A::SignedInt, A::Float, A::UnsignedInt};
    assert(VideoCore::Surface::decodes == 5);
    for (int i = 0; i < 8; ++i) assert(info.color_output_types[i] == expected[i]);
}
""")

    def test_vertex_slots(self):
        src = (SRC / 'buffer_cache/buffer_cache.h').read_text()
        start = src.index('for (u32 index = 0;', src.index('HostBindings<typename P::Buffer> host_bindings;'))
        end = src.index('\n        if (any_valid)', start)
        run(r"""
#include <algorithm>
#include <cassert>
using u32 = unsigned;
namespace Dirty { constexpr u32 VertexBuffer0 = 0; }
namespace Common::Rp4Trace { int up_site = 0; }
struct Binding { u32 device_addr, size, buffer_id; };
struct Buffer {
    int touch{}, sync{}, marks{};
    u32 Offset(u32 off) { return off; }
};
void TouchBuffer(Buffer& b, u32) { ++b.touch; }
void SynchronizeBuffer(Buffer& b, u32, u32) { ++b.sync; }
void Rp4MarkVertexUsage(Buffer& b, u32, u32) { ++b.marks; }
template<bool IS_OPENGL> void check() {
    constexpr u32 NUM_VERTEX_BUFFERS = 7, NULL_BUFFER_ID = 0;
    struct { Binding vertex_buffers[7]; } slots{{
        {}, {}, {23,16,1}, {42,32,2}, {}, {12,0,3}, {}
    }};
    auto* channel_state = &slots;
    Buffer slot_buffers[4]{};
    bool flags[7]{false, true, false, true, true, false, false};
    bool any_valid = false;
    struct { u32 min_index = 7, max_index = 0; } host_bindings;
""" + src[start:end] + r"""
    assert(any_valid && host_bindings.min_index == 1 && host_bindings.max_index == 4);
    for (bool dirty : flags) assert(!dirty);
    assert(slot_buffers[0].sync == (IS_OPENGL ? 4 : 2));
    for (unsigned i : {1,2,3}) assert(slot_buffers[i].sync == 1 && slot_buffers[i].touch == 1);
    assert(slot_buffers[1].marks == (IS_OPENGL ? 0 : 1));
    assert(slot_buffers[2].marks == 0); // marked later with the dirty range
}
int main() { check<false>(); check<true>(); }
""")


if __name__ == '__main__':
    unittest.main()
