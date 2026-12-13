"""Exercise the Eden patch's upload grouping against synthetic buffer boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class UploadGrouping(unittest.TestCase):
    def test_adjacent_pages(self):
        self.check_patch('rp4-tuning.diff')

    def test_adjacent_pages_nightly(self):
        self.check_patch('experiments/np96.patch')

    def check_patch(self, name):
        patch = (Path(__file__).parent / name).read_text()
        start = patch.rindex('\n+', 0, patch.index('// Group nearby pending CPU uploads')) + 1
        end = patch.index('\n+#endif', start)
        body = '\n'.join(s[1:] for s in patch[start:end].splitlines())
        code = r"""
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <vector>

using u8 = uint8_t;
using u32 = uint32_t;
using u64 = uint64_t;
using DAddr = u64;
constexpr u64 DEVICE_PAGESIZE = 4096;
constexpr bool IS_OPENGL = false, USE_MEMORY_MAPS_FOR_UPLOADS = true;

namespace Common {
u64 AlignUp(u64 x, u64 p) { return (x + p - 1) / p * p; }
u64 AlignDown(u64 x, u64 p) { return x / p * p; }
}
namespace Settings {
struct Values {
    struct Limit { u32 n{}; u32 GetValue() const { return n; } } rp4_upload_pages;
} values;
}
constexpr u64 unit = DEVICE_PAGESIZE;
struct Buffer {
    u64 bytes;
    u64 SizeBytes() { return bytes; }
};
struct Pages {
    u64 clean = 0, gpu = 0, unmapped = 0;
    bool IsRegionCpuModified(u64 a, u64) { return a != clean; }
    bool IsRegionGpuModified(u64 a, u64) { return a == gpu; }
    template<class T> T* GetPointer(u64 a) {
        static T mapped;
        return a == unmapped ? nullptr : &mapped;
    }
    void ForEachUploadRange(u64 a, u64 bytes, auto f) {
        assert(bytes && a % unit == 0 && bytes % unit == 0);
        f(a, bytes);
    }
};
struct Copy { u64 dst_offset, size; };

u64 total(u32 limit, u64 bytes, Pages memory_tracker = {}, u64 written = 0,
          u64 first = unit, u64 size = unit) {
    Settings::values.rp4_upload_pages.n = limit;
    auto& device_memory = memory_tracker;
    auto IsRegionGpuModified = [&](u64 a, u64) { return a == written; };
    const DAddr buffer_start = 32 * unit;
    const DAddr device_addr = buffer_start + unit;
    Buffer buffer{bytes};
    std::vector<Copy> upload_copies{{unit, first}};
    u64 staging_offset = first, largest_copy = first;
    [[maybe_unused]] u64& total_size_bytes = staging_offset;
    auto add_range = [&](u64 a, u64 n) {
        assert(a + n <= buffer_start + bytes);
        upload_copies.push_back({a - buffer_start, n});
        staging_offset += n;
    };
""" + body + r"""
    assert(upload_copies.size() == 1);
    assert(upload_copies.front().size == staging_offset && largest_copy == staging_offset);
    return staging_offset;
}

int main() {
    constexpr u64 end = 16 * unit;
    assert(total(0, end) == unit);
    assert(total(1, end) == 2 * unit);
    assert(total(100, end) == 9 * unit);
    assert(total(8, 2 * unit) == unit);
    assert(total(8, 4 * unit + 100) == 3 * unit);
    assert(total(8, end, {.clean = 34 * unit}) == unit);
    assert(total(8, end, {.gpu = 35 * unit}) == 2 * unit);
    assert(total(8, end, {.unmapped = 36 * unit}) == 3 * unit);
    assert(total(8, end, {}, 37 * unit) == 4 * unit);
    assert(total(8, end, {}, 0, 512) == 512);
    assert(total(8, end, {}, 0, unit, 2 * unit) == unit);
}
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'uploads'
            subprocess.run([os.environ.get('CXX', 'c++'), '-x', 'c++', '-std=c++20',
                            '-o', path, '-'], input=code, text=True, check=True)
            subprocess.run([path], check=True)


if __name__ == '__main__':
    unittest.main()
