"""Compile the ARM NCE entry and exit code with fake guest execution.

Run with EDEN_SRC pointing at the patched Eden source. No Android device needed.
"""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


STUB = r"""
#include <atomic>
#include <cassert>
#include <cstdint>
#include <map>

using u64 = uint64_t;
enum class HaltReason : u64 { None=0, BreakLoop=1, GuestExit=2 };
bool True(HaltReason r) { return r != HaltReason::None; }
#define LOG_INFO(...) ((void)0)

struct Params {
    u64 tpidr_el0{}, tpidrro_el0{};
    void *native_context{};
    bool is_running{}, locked{true};
};
void UnlockThreadParameters(Params *p) { assert(p->locked); p->locked=false; }

namespace Kernel {
struct KThread {
    Params params;
    Params& GetNativeExecutionParameters() { return params; }
    KThread* GetOwnerProcess() { return this; }
    std::map<u64,u64> handlers;
    const auto& GetPostHandlers() { return handlers; }
};
}
struct Context {
    u64 pc{}, tpidr_el0{}, tpidrro_el0{};
    std::atomic<u64> esr_el1{};
    void *parent{};
};
struct ArmNce {
    Context m_guest_ctx;
    int m_thread_id{};
    Kernel::KThread* m_running_thread{};
    int entries{};
    HaltReason Enter(Params *p) {
        assert(p->locked && p->is_running && p->native_context == &m_guest_ctx);
        assert(p->tpidrro_el0 == 0x2000 && p->tpidr_el0 == 0x3000);
        ++entries;
        p->tpidr_el0 = 0x4000;  // Guest writes the writable TLS register.
        return HaltReason::GuestExit;
    }
    HaltReason ReturnToRunCodeByTrampoline(Params *p, Context*, u64) { return Enter(p); }
    HaltReason ReturnToRunCodeByExceptionLevelChange(int, Params *p) { return Enter(p); }
    void UnlockThread(Kernel::KThread*);
    HaltReason RunThread(Kernel::KThread*);
};
"""

CHECK = r"""
int main() {
    for (auto stale : {0u, 0x9000u}) {
        for (int path = 0; path < 4; ++path) {
            Kernel::KThread thread;
            ArmNce cpu;
            auto& ctx = cpu.m_guest_ctx;
            ctx.tpidrro_el0 = 0x2000;
            ctx.tpidr_el0 = 0x3000;
            thread.params.tpidr_el0 = thread.params.tpidrro_el0 = stale;
            if (path == 0) {
                ctx.esr_el1 = static_cast<u64>(HaltReason::BreakLoop);
                auto hr = cpu.RunThread(&thread);
                assert(hr == HaltReason::BreakLoop);
            } else if (path >= 2) {
                if (path == 3) thread.handlers[ctx.pc] = 1;
                auto hr = cpu.RunThread(&thread);
                assert(hr == HaltReason::GuestExit);
            }
            // A single step (path 1) skips guest execution too.
            cpu.UnlockThread(&thread);
            assert(!thread.params.locked && !thread.params.is_running);
            assert(!thread.params.native_context && !cpu.m_running_thread);
            assert(cpu.entries == (path >= 2));
            if (ctx.tpidrro_el0 != 0x2000) return 10;
            if (ctx.tpidr_el0 != (path >= 2 ? 0x4000 : 0x3000)) return 11;
        }
    }
}
"""


@unittest.skipUnless(os.environ.get('EDEN_SRC'), 'Set EDEN_SRC to a patched Eden checkout')
class TlsTest(unittest.TestCase):
    def test_early_and_real_exits(self):
        path = Path(os.environ['EDEN_SRC']) / 'src/core/arm/nce/arm_nce.cpp'
        source = path.read_text()
        code = source[source.index('void ArmNce::UnlockThread('):
                      source.index('HaltReason ArmNce::StepThread(')]
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'nce'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-x', 'c++',
                            '-', '-o', exe], input=STUB + code + CHECK, text=True, check=True)
            result = subprocess.run([exe])
            self.assertEqual(result.returncode, 0, '10 = read-only TLS lost, 11 = writable TLS lost')


if __name__ == '__main__':
    unittest.main()
