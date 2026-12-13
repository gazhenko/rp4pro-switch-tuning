"""Compile the patched Eden presentation decision with recording stand-ins."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class PresentTick(unittest.TestCase):
    def test_checked_fence_reuses_frame_submission(self):
        root = Path(os.environ['EDEN_SRC']) / 'src/video_core/renderer_vulkan'
        renderer = (root / 'renderer_vulkan.cpp').read_text()
        manager = (root / 'vk_present_manager.cpp').read_text()
        swap = (root / 'vk_swapchain.cpp').read_text()
        store = 'frame->render_tick = scheduler.Flush(*frame->render_ready);'
        self.assertLess(renderer.index(store), renderer.index('present_manager.Present(frame);'))
        guard = manager.index('const bool fence_only = wait_for_copy && ')
        decision = manager[guard:manager.index(';', guard) + 1]
        start = manager.index('if (wait_for_copy) {', guard)
        wait = manager[start:manager.index('\n}', start)]
        start = swap.index('void Swapchain::Present(')
        select = swap[start:swap.index('#ifdef __ANDROID__', start)]
        program = r"""
#include <array>
#include <cassert>
#include <cstdint>
using u64 = std::uint64_t;
using VkResult = int;
using VkSemaphore = int;
namespace vk {
void Check(int status) { if (status) throw status; }
}
namespace Settings {
struct Flag { bool value; bool GetValue() const { return value; } };
struct { Flag rp4_fence_only; } values;
}
struct Frame {
    u64 render_tick{};
    struct { int n{}, status{}; int Wait() { ++n; return status; } } present_done;
};
struct Swapchain {
    unsigned image_index = 1;
    std::array<u64,3> resource_ticks{111, 0, 333};
    void Present(VkSemaphore, u64);
};
""" + select + r"""
}
int main() {
    constexpr u64 big = (u64{1} << 33) + 57;
    for (bool waiting : {true, false}) {
        for (bool opt : {true, false}) {
            for (int result : {0, 1, -4}) {
                for (u64 tick : {u64{0}, big-10, big, big+6}) {
                    Frame f;
                    auto* frame = &f;
                    f.render_tick = tick;
                    f.present_done.status = result;
                    Swapchain swapchain;
                    swapchain.resource_ticks[1] = big;
                    const VkSemaphore render_semaphore{};
                    const bool wait_for_copy = waiting;
                    Settings::values.rp4_fence_only.value = opt;
                    bool failed = false;
                    try {
""" + decision + wait + r"""
                    } catch (int code) {
                        assert(code == result);
                        failed = true;
                    }
                    assert(f.present_done.n == int(waiting));
                    assert(failed == (waiting && opt && result != 0));
                    assert(swapchain.resource_ticks[0] == 111 && swapchain.resource_ticks[2] == 333);
                    const bool change = waiting && opt && !result && tick && tick < big;
                    assert(swapchain.resource_ticks[1] == (change ? tick : big));
                }
            }
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = str(Path(tmp) / 'present')
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-O2', '-Wall', '-Werror',
                            '-x', 'c++', '-', '-o', exe], input=program, text=True, check=True)
            subprocess.run([exe], check=True, cwd=tmp)


if __name__ == '__main__':
    unittest.main()
