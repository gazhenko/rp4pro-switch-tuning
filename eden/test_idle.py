"""Exercise Eden's actual interrupt, clear and idle functions without a device.

Set EDEN_SRC to the patched Eden tree. The test clock advances one microsecond
per sample. The wrapper records transitions into the real condition variable.
"""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


STUBS = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <mutex>
#include <thread>

using u32 = uint32_t;
struct Option {
    u32 value = 0;
    u32 GetValue() const { return value; }
};
namespace Settings { struct { Option rp4_idle_us; } values; }
struct FakeClock {
    static inline unsigned ticks;
    static auto now() { return std::chrono::microseconds{ticks++}; }
};
struct Wait {
    std::condition_variable cv;
    std::atomic<bool> parked{false};
    void notify_one() { cv.notify_one(); }
    template<class Lock, class Predicate>
    void wait(Lock& lock, Predicate pred) {
        if (!pred()) parked = true;
        cv.wait(lock, pred);
    }
};
struct Interface {
    unsigned calls = 0;
    void SignalInterrupt(int*) { ++calls; }
};
struct PhysicalCore {
    std::mutex m_guard;
    Wait m_on_interrupt;
    std::atomic<bool> m_is_interrupted{};
    bool m_is_single_core{};
    size_t m_core_index{};
    Interface* m_arm_interface{};
    int* m_current_thread{};
    void Interrupt();
    bool IsInterrupted() const;
    void ClearInterrupt();
    void Idle();
    void Tick() {
        // In one case, deliver an interrupt part way through the poll.
        if (interruptAt && FakeClock::ticks == interruptAt) Interrupt();
    }
    unsigned interruptAt = 0;
};
"""

CASES = r"""
void parked(unsigned budget, unsigned core_index, bool single, unsigned ticks) {
    PhysicalCore core{};
    core.m_core_index = core_index;
    core.m_is_single_core = single;
    Settings::values.rp4_idle_us.value = budget;
    FakeClock::ticks = 0;
    std::thread sleeper([&] { core.Idle(); });
    while (!core.m_on_interrupt.parked) std::this_thread::yield();
    core.Interrupt();
    sleeper.join();
    assert(core.IsInterrupted() && FakeClock::ticks == ticks);
    core.ClearInterrupt();
    assert(!core.IsInterrupted());
}
int main() {
    parked(0, 0, false, 0);
    parked(32, 3, false, 0);
    parked(32, 1, true, 0);
    parked(18, 0, false, 19);
    parked(32, 2, false, 33);
    parked(500000, 1, false, 51);
    PhysicalCore core{};
    Settings::values.rp4_idle_us.value = 32;
    FakeClock::ticks = 0;
    core.Interrupt();
    core.Idle();
    assert(!core.m_on_interrupt.parked && FakeClock::ticks == 0);
    core.ClearInterrupt();
    core.interruptAt = 7;
    core.Idle();
    assert(core.IsInterrupted() && !core.m_on_interrupt.parked && FakeClock::ticks == 7);
    core.ClearInterrupt();
    Interface arm;
    core.m_arm_interface = &arm;
    core.Interrupt();
    assert(arm.calls == 1 && core.IsInterrupted());
}
"""


@unittest.skipUnless(os.environ.get("EDEN_SRC"), "Set EDEN_SRC to a patched Eden checkout")
class Idle(unittest.TestCase):
    def test_park_wake_and_poll(self):
        root = Path(os.environ["EDEN_SRC"])
        cpp = (root / "src/core/hle/kernel/physical_core.cpp").read_text()
        start = cpp.index("void PhysicalCore::Idle()")
        code = cpp[start:cpp.index("} // namespace Kernel", start)]
        self.assertIn('asm volatile("yield");', code)
        code = code.replace("#if defined(__ANDROID__) && defined(__aarch64__)", "#if 1")
        code = code.replace("std::chrono::steady_clock::now()", "FakeClock::now()")
        code = code.replace('asm volatile("yield");', "Tick();")
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "idle"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++20", "-pthread",
                            "-O2", "-x", "c++", "-", "-o", exe],
                           input=STUBS + code + CASES, text=True, check=True)
            subprocess.run([exe], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
