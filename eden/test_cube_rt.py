"""Exercise the six-face render target decision in the patched Eden tree."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class CubeTargets(unittest.TestCase):
    def test_complete_and_partial_faces(self):
        tree = Path(os.environ['EDEN_SRC'])
        source = (tree / 'src/video_core/texture_cache/texture_cache.h').read_text()
        start = source.index('template <class Regs, class Image>\nbool Rp4CubeFacesMatch(')
        end = source.index('\n}\n', start) + 3
        code = r"""
#include <array>
#include <cassert>
#include <cstdint>
#include <optional>
using s32 = int;
using u32 = unsigned;

enum class ImageType { e2D, e3D };
enum class PixelFormat { B10G11R11_FLOAT, Other };
struct Size {
    unsigned width = 16, height = 16, depth = 1;
};
struct Base {
    s32 level, layer;
};
struct ImageInfo {
    ImageType type = ImageType::e2D;
    PixelFormat format = PixelFormat::B10G11R11_FLOAT;
    int num_samples = 1;
    bool is_sparse = false;
    Size size;
    struct {
        int layers = 6, levels = 5;
    } resources;
    struct {
        unsigned width = 0, height = 0, depth = 0;
    } block;
    unsigned tile_width_spacing = 0;
    ImageInfo() = default;
    template <class Rt> ImageInfo(const Rt &rt, int) { *this = rt.info; }
};
struct Image {
    uint64_t gpu_addr = 1, guest_size_bytes = 6;
    ImageInfo info;
    std::array<Base, 6> map;
    std::optional<Base> TryFindBase(unsigned addr) const {
        if (!addr || addr > 6)
            return {};
        return map[addr - 1];
    }
};
struct Regs {
    int anti_alias_samples_mode = 0;
    struct {
        unsigned x = 0, y = 0, width = 8, height = 8;
    } surface_clip;
    struct {
        unsigned count = 6;
    } rt_control;
    struct Rt {
        ImageInfo info;
        uint64_t addr = 0;
        unsigned base_layer = 0, format = 1;
        uint64_t Address() const { return addr; }
    };
    std::array<Rt, 6> rt;
};
""" + source[start:end] + r"""
int main() {
    Image im;
    Regs g;
    for (int i = 0; i < 6; ++i) {
        im.map[i] = {1, i};
        auto &rt = g.rt[i];
        rt.addr = i + 1;
        rt.info.size.height = 8;
        rt.info.resources = {1, 1};
    }
    assert(Rp4CubeFacesMatch(g, im));
    auto old = g;
    auto base = im;
    auto reject = [&] {
        assert(!Rp4CubeFacesMatch(g, im));
        g = old;
        im = base;
    };
    g.surface_clip.x = 1;
    reject();
    g.surface_clip.width = 16;
    reject();
    g.surface_clip.height = 7;
    reject();
    g.rt_control.count = 5;
    reject();
    g.rt[5].addr = 0;
    reject();
    g.rt[4].addr = 2;
    reject();
    g.rt[2].addr = 9;
    reject();
    // TryFindBase uses a 32-bit offset. A different 64-bit address must fail.
    g.rt[2].addr += 1ull << 32;
    reject();
    im.map[1].level = 2;
    reject();
    im.map[4].layer = 3;
    reject();
    im.info.resources.layers = 7;
    reject();
    im.info.size.height = 32;
    reject();
    im.info.is_sparse = true;
    reject();
    im.info.format = PixelFormat::Other;
    reject();
    g.rt[2].info.type = ImageType::e3D;
    reject();
    im.info.type = ImageType::e3D;
    reject();
    im.info.block.depth = 1;
    reject();
    g.rt[5].info.size.height = 16;
    reject();
    g.surface_clip.y = 1;
    reject();
    g.rt[4].info.resources.layers = 2;
    reject();
    g.rt[1].base_layer = 1;
    reject();
    g.rt[5].format = 2;
    reject();
    g.rt[5].info.size.width = 32;
    reject();
    g.rt[2].info.num_samples = 2;
    reject();
    im.info.num_samples = 2;
    reject();
    im.info.size = {64, 64, 1};
    for (auto &face : im.map)
        face.level = 3;
    reject();
    im.guest_size_bytes = 5;
    reject();
    im.gpu_addr = 2;
    reject();
    im.info.resources.levels = 4;
    reject();
    im.info.tile_width_spacing = 1;
    reject();
    g.rt[4].info.block.width = 1;
    reject();
    g.rt[0].info.format = PixelFormat::Other;
    reject();
}
"""
        with tempfile.TemporaryDirectory() as folder:
            binary = str(Path(folder) / 'test')
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-Wall', '-Werror',
                            '-x', 'c++', '-', '-o', binary], input=code, text=True, check=True)
            subprocess.run([binary], check=True)


if __name__ == '__main__':
    unittest.main()
