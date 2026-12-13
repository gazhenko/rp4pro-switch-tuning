"""Exercise the per-game NvMap release wait with emulated time and queue progress."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


MAIN = r"""
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
using u64 = std::uint64_t;
using namespace std::chrono_literals;
static int timeouts, successes;
#define LOG_WARNING(...) ++timeouts
#define LOG_INFO(...) ++successes
struct DummyThread {
    bool stopped = false;
    DummyThread get_stop_token() const { return *this; }
    bool stop_requested() const { return stopped; }
};
struct ThreadManager {
    bool is_async = true;
    DummyThread thread;
    struct {
        std::atomic<u64> last_fence{0};
        std::atomic<u64> signaled_fence{0};
    } state;
    void WaitForSubmittedReads();
};
static ThreadManager gpu;
struct Clock {
    static inline std::chrono::microseconds t{};
    static auto now() { return t; }
};
static int action = 0;
static void next(std::chrono::microseconds dt) {
    assert(dt > 0us);
    Clock::t += dt;
    assert(Clock::t <= 8ms);
    if (action == 1) {
        gpu.state.last_fence++;
        gpu.state.signaled_fence++;
    }
    if (action == 2) gpu.thread.stopped = true;
}
@CODE@
int main() {
    gpu.WaitForSubmittedReads();
    gpu.state.last_fence = 3;
    gpu.is_async = false;
    gpu.WaitForSubmittedReads();
    assert(Clock::t == 0us && successes == 0 && timeouts == 0);
    gpu.is_async = true;
    action = 1;
    gpu.WaitForSubmittedReads();
    assert(Clock::t == 150us && successes == 1);
    assert(gpu.state.signaled_fence == 3 && gpu.state.last_fence == 6);
    Clock::t = 0us;
    action = 0;
    gpu.WaitForSubmittedReads();
    assert(Clock::t == 8ms && timeouts == 1);
    Clock::t = 0us;
    action = 2;
    gpu.WaitForSubmittedReads();
    assert(Clock::t == 50us);
    Clock::t = 0us;
    gpu.WaitForSubmittedReads();
    assert(Clock::t == 0us);
}
"""


@unittest.skipUnless(os.environ.get('EDEN_SRC'), 'Set EDEN_SRC to the RP4 source')
class SubmittedReads(unittest.TestCase):
    def test_wait(self):
        src = Path(os.environ['EDEN_SRC']) / 'src'
        nv = (src / 'core/hle/service/nvdrv/devices/nvmap.cpp').read_text()
        nv = nv[nv.index('NvResult nvmap::IocFree'):]
        self.assertLess(nv.index('rp4_guest_priority.GetValue()'), nv.index('WaitForSubmittedReads()'))
        self.assertLess(nv.index('WaitForSubmittedReads()'), nv.index('file.FreeHandle('))
        cpp = (src / 'video_core/gpu_thread.cpp').read_text()
        start = cpp.index('void ThreadManager::WaitForSubmittedReads()')
        code = cpp[start:cpp.index('\n}', start) + 2]
        code = code.replace('std::chrono::steady_clock::now()', 'Clock::now()')
        code = code.replace('std::this_thread::sleep_for', 'next')
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'wait'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-x', 'c++', '-',
                            '-o', str(exe)], input=MAIN.replace('@CODE@', code),
                           text=True, check=True)
            subprocess.run([exe], check=True, timeout=5)


if __name__ == '__main__':
    unittest.main()
