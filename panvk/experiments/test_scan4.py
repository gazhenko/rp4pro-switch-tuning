"""Execute the driver patch's workgroup prefix sum against a serial oracle."""
from pathlib import Path
import subprocess
import tempfile
import unittest

HEADER = r"""
#include <array>
#include <barrier>
#include <cassert>
#include <cstdint>
#include <random>
#include <thread>
#include <vector>

#define XFB_WG 256
#define local
static thread_local struct { uint32_t x; } cl_local_id;
static thread_local unsigned waits;
static std::barrier gate(XFB_WG);
#define barrier(scope) do { ++waits; gate.arrive_and_wait(); } while (0)
"""

TEST = r"""
int main() {
    using Group = std::array<uint32_t, XFB_WG>;
    std::vector<Group> inputs;
    std::mt19937 rng(0x4714);
    for (unsigned n : {0, 1, 3, 4, 15, 16, 17, 63, 64, 65, 127, 255, 256}) {
        for (unsigned limit : {1u, 3u, 0xffffffffu}) {
            Group values{};
            for (unsigned i = 0; i < n; ++i)
                values[i] = rng() & limit;
            inputs.push_back(values);
        }
    }
    for (uint32_t value : {1u, 0xffffffffu}) {
        Group values;
        values.fill(value);
        inputs.push_back(values);
    }
    // Shared storage persists across chunks. No host barriers between calls.
    uint32_t mem[2 * XFB_WG + 2]{};
    mem[0] = 42;
    mem[2 * XFB_WG + 1] = 17;
    std::vector<std::thread> lanes;
    for (uint32_t tid = 0; tid < XFB_WG; ++tid) {
        lanes.emplace_back([&, tid] {
            cl_local_id.x = tid;
            for (const auto &row : inputs) {
                uint32_t total = 0, expected = 0, prefix = 0;
                waits = 0;
                const auto actual = xfb_gs_scan4(row[tid], mem + 1, &total);
                for (unsigned i = 0; i < XFB_WG; ++i) {
                    if (i < tid)
                        prefix += row[i];
                    expected += row[i];
                }
                assert(prefix == actual);
                assert(total == expected);
                assert(waits == 6);
            }
        });
    }
    for (auto &t : lanes)
        t.join();
    assert(mem[0] == 42 && mem[2 * XFB_WG + 1] == 17);
}
"""


class Scan4(unittest.TestCase):
    def test_group(self):
        patch = Path(__file__).with_name("6g-scan4.patch").read_text()
        self.assertEqual(patch.count("+   local uint32_t tmp[2 * XFB_WG];"), 2)
        self.assertEqual(patch.count("= xfb_gs_scan4("), 2)
        added = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+"))
        start = added.index("static uint32_t\nxfb_gs_scan4(")
        end = added.index("\n}", start) + 2
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "test_scan4"
            subprocess.run(["c++", "-std=c++20", "-O2", "-pthread", "-x", "c++",
                            "-", "-o", exe], input=HEADER + added[start:end] + TEST,
                           text=True, check=True)
            subprocess.run([exe], timeout=30, check=True)


if __name__ == "__main__":
    unittest.main()
