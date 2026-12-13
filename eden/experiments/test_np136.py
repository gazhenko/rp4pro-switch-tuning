"""Check the Android ARM64 ticket lock with Dynarmic's actual exclusive monitor."""
from pathlib import Path
import os
import platform
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.environ.get('EDEN_SRC'), 'Set EDEN_SRC to the patched source')
@unittest.skipUnless(platform.machine() in ('arm64', 'aarch64'), 'Needs an ARM64 host')
class Monitor(unittest.TestCase):
    def test_lock_and_reservations(self):
        src = Path(os.environ['EDEN_SRC'])
        dyn = src / 'src/dynarmic/src'
        # Compile only the direct lock implementation, without the code generator.
        lock = (dyn / 'dynarmic/common/spin_lock_arm64.cpp').read_text()
        header = (dyn / 'dynarmic/common/spin_lock.h').read_text()
        if 'next_ticket' not in header:
            self.skipTest('Apply the np136 experiment to the np130 source first')
        header = header.replace('#if defined(__ANDROID__) && defined(__aarch64__)', '#if 1')
        start = lock.index('void SpinLock::Lock()')
        end = lock.index('#else', start)
        direct = lock[start:end]
        monitor = (dyn / 'dynarmic/backend/arm64/exclusive_monitor.cpp').read_text()
        monitor = monitor.replace('#include "common/assert.h"', '')  # not used
        includes = ['-I' + str(dyn)]
        if 'BOOST_INCLUDE' in os.environ:
            includes.append('-I' + os.environ['BOOST_INCLUDE'])
        else:
            for folder in sorted((src / '.cache/cpm/boost').glob('*/libs/*/include')):
                includes.append('-I' + str(folder))
        cpp = monitor + '\nnamespace Dynarmic {\n' + direct + '\n}\n' + r'''
#include <atomic>
#include <cassert>
#include <thread>
#include <vector>
using namespace Dynarmic;
int main() {
    SpinLock lock;
    // Enqueue three waiters in a known order, while crossing the wrap point.
    lock.next_ticket = lock.serving = UINT32_MAX - 1;
    lock.Lock();
    std::vector<std::thread> queued;
    std::atomic<unsigned> entered{0};
    for (unsigned i = 0; i < 3; ++i) {
        queued.emplace_back([&, i] {
            lock.Lock();
            assert(entered.fetch_add(1, std::memory_order_relaxed) == i);
            lock.Unlock();
        });
        while (lock.next_ticket.load() != i) std::this_thread::yield();
    }
    assert(entered == 0);
    lock.Unlock();
    lock.Lock();
    assert(entered == 3);  // the previous owner cannot bypass queued waiters
    lock.Unlock();
    for (auto& thread : queued) thread.join();
    assert(lock.next_ticket.load() == 3 && lock.serving.load() == 3);
    ExclusiveMonitor m{4};
    constexpr VAddr a = 16, b = 32;
    using Value = std::uint32_t;
    std::atomic<Value> counter{0};
    auto read = [&](size_t cpu, VAddr key) {
        return m.ReadAndMark<Value>(cpu, key, [&] { return counter.load(std::memory_order_relaxed); });
    };
    auto bump = [&](size_t cpu, VAddr key) {
        return m.DoExclusiveOperation<Value>(cpu, key, [&](Value saved) {
            // A successful reservation for a must have excluded all intervening bumps.
            assert(saved == counter.load(std::memory_order_relaxed));
            counter.store(saved + 1, std::memory_order_relaxed);
            return true;
        });
    };
    assert(!bump(0, a));
    read(0, a);
    read(1, a);
    read(2, b);
    assert(bump(0, a));
    assert(!bump(1, a));
    assert(m.DoExclusiveOperation<Value>(2, b, [](Value v) { return v == 0; }));
    read(3, a);
    m.ClearProcessor(3);
    assert(!bump(3, a));
    read(3, a);
    m.Clear();
    assert(!bump(3, a));
    read(0, a);
    assert(!m.DoExclusiveOperation<Value>(0, a, [](Value) { return false; }));
    assert(!bump(0, a));
    constexpr int n = 50000;
    std::atomic<int> ready{0};
    std::vector<std::thread> threads;
    for (size_t i = 0; i < 4; ++i) {
        threads.emplace_back([&, i] {
            ++ready;
            while (ready.load() != 4) std::this_thread::yield();
            for (int step = 0; step < n; ++step) {
                do { read(i, a); } while (!bump(i, a));
            }
        });
    }
    for (auto& t : threads) t.join();
    assert(counter == 1 + n * 4);
}
'''
        with tempfile.TemporaryDirectory() as temp:
            hdr = Path(temp) / 'dynarmic/common/spin_lock.h'
            hdr.parent.mkdir(parents=True)
            hdr.write_text(header)
            includes.insert(0, '-I' + temp)
            path = Path(temp) / 'test.cpp'
            path.write_text(cpp)
            exe = Path(temp) / 'monitor'
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++20', '-O3', '-pthread',
                            *includes, str(path), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=20)


if __name__ == '__main__':
    unittest.main()
