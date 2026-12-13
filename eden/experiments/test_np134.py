"""Exercise the rare-gap sampler with a deterministic clock and synthetic responses."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.environ.get('EDEN_SRC'), 'Set EDEN_SRC to the np134 patched source')
class StallSampler(unittest.TestCase):
    def test_sampling_after_delay(self):
        root = Path(os.environ['EDEN_SRC'])
        src = (root / 'src/common/rp4_trace.cpp').read_text()
        if 'struct alignas(64) SampleSlot' not in src:
            self.skipTest('Apply the np134 experiment to the np130 source first')
        structs = src[src.index('struct alignas(64) SampleSlot'):src.index('void Snapshot(')]
        poll = src[src.index('void Collect('):src.index('} // Anonymous namespace\n\nvoid WatchGameCore')]
        body = r'''
#include <cassert>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <vector>
#include <sys/types.h>

using std::size_t;
''' + structs + r'''
static uint64_t now;
static bool enabled = true;
static int requests;
static void Emit() {}
static uint64_t NowNs() {return now;}
static bool EnableSnapshots() {return enabled;}
static std::vector<unsigned> events;
static void WriteSample(uint64_t, pid_t, uint16_t kind, uint32_t) {events.push_back(kind);}
#include <signal.h>
#ifndef SYS_tgkill
static constexpr int SYS_tgkill = 1;
#endif
static int sample_tid() {return 10;}
static int sample_pid() {return 11;}
static int fake_signal(int, int, int tid, int) {
    assert(now - last_frame.load() > 48000000);
    assert(tid == 12);
    ++requests;
    if (requests == 1) return -1;
    slots[0].pc = 0x100200;
    slots[0].ns = now;
    slots[0].state.store(2);
    last_frame.store(now);
    return 0;
}
static void fake_sleep(std::chrono::milliseconds ms) {now += ms.count() * 1000000;}
''' + poll.replace('getpid()', 'sample_pid()').replace('gettid()', 'sample_tid()').replace('syscall(SYS_tgkill', 'fake_signal(SYS_tgkill').replace(
            'std::this_thread::sleep_for', 'fake_sleep') + r'''
int main() {
    auto& slot = slots[0];
    slot.tid = 12;
    slot.jit = 0x100000;
    slot.prelude = 128;
    spin_base = 0x90000000;
    auto sample = [&](uintptr_t pc, unsigned expected) {
        slot.state.store(2);
        slot.ns = 100;
        slot.pc = pc;
        const auto n = events.size();
        Collect(slot, 10);
        Collect(slot, 10);
        assert(slot.state.load() == 0 && events.size() == n + 1 && events.back() == expected);
    };
    sample(0x10007f, 186);
    sample(0x100080, 185);
    sample(0x9000000c, 187);
    sample(reinterpret_cast<uintptr_t>(&Emit) + 8, 188);
    sample(reinterpret_cast<uintptr_t>(&Emit) - 4, 188);
    slot.ns = 9;
    slot.state.store(2);
    Collect(slot, 10);
    assert(slot.state.load() == 0 && events.size() == 5);
    now = 1;
    WatchStalls(1);
    assert(requests == 0);
    last_frame.store(now);
    WatchStalls(1);
    assert(requests > 15 && requests < 23);
    int good = requests;
    enabled = false;
    WatchStalls(1);
    assert(requests == good);
}
'''
        with tempfile.TemporaryDirectory() as temp:
            t = Path(temp)
            (t / 'test.cpp').write_text(body)
            subprocess.run(['clang++', '-std=c++20', '-O2', str(t / 'test.cpp'),
                            '-o', str(t / 'test')], check=True)
            subprocess.run([str(t / 'test')], timeout=5, check=True)


if __name__ == '__main__':
    unittest.main()
