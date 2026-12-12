"""Run the RP4 deadline and Vulkan feedback logic against a simulated panel."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class RefreshFeedbackTest(unittest.TestCase):
    def test_panel_alignment(self):
        patch = Path(__file__).with_name('np71.patch').read_text()

        def block(first):
            start = patch.index('+' + first)
            lines = []
            for line in patch[start:].splitlines():
                if line.startswith('@@'):
                    break
                if not line.startswith('-'):
                    lines.append(line[1:])
                if line in ('+}', ' }'):
                    return '\n'.join(lines)
            self.fail(f'Incomplete function starting at {first}')

        clock = block('constexpr std::chrono::nanoseconds Rp4Refresh')
        sample = block('void Swapchain::SampleRefresh')
        program = """
#include <algorithm>
#include <array>
#include <cassert>
#include <chrono>
#include <cstdint>
using namespace std::chrono;
using u32 = uint32_t;
constexpr int VK_SUCCESS = 0, VK_INCOMPLETE = 5;
struct VkPastPresentationTimingGOOGLE { uint64_t actualPresentTime; };
#define LOG_INFO(...)
#define LOG_WARNING(...)
struct Swapchain {
    void SampleRefresh(nanoseconds, u32);
    nanoseconds rp4_phase{-1}, rp4_next_present{};
    u32 rp4_samples{};
    struct { int* GetLogical() { return &value; } int value{}; } device;
    int handle{}; int* swapchain = &handle;
    int (*rp4_past)(int, int, u32*, VkPastPresentationTimingGOOGLE*);
};
""" + clock + '\n' + sample + """
constexpr auto panel = 16'661'245ns;
constexpr auto base = 4000*panel + 16ms;
int history(int, int, u32* count, VkPastPresentationTimingGOOGLE* data) {
    *count = 4;
    data[0].actualPresentTime = 0;
    data[1].actualPresentTime = (base + 2s).count();
    data[2].actualPresentTime = (base - 2*panel).count();
    data[3].actualPresentTime = base.count();
    return VK_INCOMPLETE;
}
int main() {
    Swapchain test;
    test.rp4_past = history;
    test.rp4_samples = 8;
    test.SampleRefresh(base + 30ms, 1800);
    assert(test.rp4_phase == (16ms+1800us)%panel);
    // In steady state, retain the grid when a single frame misses a refresh.
    for (nanoseconds phase=0ns; phase<panel; phase+=150us) {
        nanoseconds next{};
        auto first=phase + 100*panel;
        assert(Rp4AlignedDeadline(first-5ms, next, phase) == first);
        for (int i = 1; i <= 6000; ++i) {
            auto when = first + (2*i)*panel;
            assert(next == when);
            auto now = when + (i%2 ? -20ms : 23ms);
            assert(Rp4AlignedDeadline(now, next, phase) == std::max(when,now));
        }
        auto resume = first + 100000*panel;
        assert(Rp4AlignedDeadline(resume-4ms, next, phase) == resume);
        assert(Rp4AlignedDeadline(first, next, phase) == first);
    }
    // Forget stale feedback after a pause. Stop querying a driver with no usable samples.
    test.rp4_next_present = base;
    test.SampleRefresh(base + 1s, 1800);
    assert(test.rp4_phase.count() < 0 && test.rp4_samples == 0);
    test.rp4_next_present = base + 4s; test.rp4_samples = 96;
    test.SampleRefresh(base + 4s, 1800);
    assert(!test.rp4_past && test.rp4_phase.count() < 0);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / 'feedback'
            subprocess.run([os.getenv('CXX', 'c++'), '-std=c++20', '-x', 'c++',
                            '-o', binary, '-'], input=program, text=True, check=True)
            subprocess.run([binary], check=True)


if __name__ == '__main__':
    unittest.main()
