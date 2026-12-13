// Standalone ARM64 check. The two real Dynarmic implementations are linked
// separately, so each call sees the same ABI as an out-of-line lock in Eden.
#include <atomic>
#include <cassert>
#include <cstdlib>
#include <cstdio>
#include <thread>
#include <vector>
#include <sched.h>
#include <time.h>
#include "Base.h"
#include "Direct.h"

static uint64_t Now() {
    timespec ts{};
    assert(clock_gettime(CLOCK_MONOTONIC, &ts) == 0);
    return uint64_t(ts.tv_sec) * 1000000000 + ts.tv_nsec;
}

template<class Lock>
void Run(const char* label, unsigned cores, unsigned n) {
    alignas(128) Lock lock;
    alignas(128) std::atomic<unsigned> value{0};
    alignas(128) std::atomic<unsigned> ready{0};
    alignas(128) std::atomic<bool> go{false};
    struct alignas(128) Range { uint64_t start{}, end{}; };
    Range times[3];
    std::vector<std::thread> threads;
    for (unsigned cpu = 0; cpu < cores; ++cpu) {
        threads.emplace_back([&, cpu] {
            cpu_set_t set;
            CPU_ZERO(&set);
            CPU_SET(4 + cpu, &set);
            if (sched_setaffinity(0, sizeof(set), &set) != 0) {
                fprintf(stderr, "CPU %u ", 4 + cpu);
                perror("thread placement");
                std::_Exit(2);
            }
            for (int i = 0; i < 2000; ++i) {
                lock.Lock();
                lock.Unlock();
            }
            ready.fetch_add(1);
            while (!go.load(std::memory_order_acquire)) asm volatile("yield");
            times[cpu].start = Now();
            for (unsigned i = 0; i < n; ++i) {
                lock.Lock();
                const auto old = value.load(std::memory_order_relaxed);
                value.store(old + 1, std::memory_order_relaxed);
                lock.Unlock();
            }
            times[cpu].end = Now();
        });
    }
    while (ready.load() != cores) std::this_thread::yield();
    go.store(true, std::memory_order_release);
    for (auto& th : threads) th.join();
    uint64_t a = times[0].start, b = times[0].end;
    for (unsigned core = 1; core < cores; ++core) {
        a = std::min(a, times[core].start);
        b = std::max(b, times[core].end);
    }
    assert(value == cores * n);
    assert(lock.storage == 0);
    printf("%s %u %u %.3f\n", label, cores, value.load(), double(b - a) / value.load());
    fflush(stdout);
}

int main() {
    for (auto cores : {1u, 3u}) {
        auto n = cores == 1 ? 500000u : 100000u;
        for (int trial : {0, 1, 1, 0, 1, 0, 0, 1}) {
            if (trial == 0) Run<Base::SpinLock>("original", cores, n);
            else Run<Direct::SpinLock>("direct", cores, n);
        }
    }
}
