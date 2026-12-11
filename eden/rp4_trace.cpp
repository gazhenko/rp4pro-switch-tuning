// SPDX-License-Identifier: GPL-3.0-or-later
#include "common/rp4_trace.h"

#ifdef __ANDROID__
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <set>
#include <thread>
#include <time.h>
#include <unistd.h>
#include <sys/system_properties.h>
#include "common/fs/path_util.h"
#endif

namespace Common::Rp4Trace {

#ifdef __ANDROID__
namespace {
struct Rec {
    uint64_t ns;
    uint32_t tid;
    uint16_t ev;
    uint16_t phase;
    uint32_t arg;
    uint32_t pad;
};
constexpr size_t Capacity = size_t{1} << 20;
std::atomic<bool> g_recording{false};
std::atomic<size_t> g_index{0};
Rec* g_buf = nullptr;
std::once_flag g_once;

uint64_t NowNs() {
    timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return uint64_t(ts.tv_sec) * 1000000000ull + uint64_t(ts.tv_nsec);
}

int PropInt(const char* name, int def) {
    char v[PROP_VALUE_MAX] = {};
    if (__system_property_get(name, v) > 0) {
        return std::atoi(v);
    }
    return def;
}

void Dump(size_t count) {
    const auto dir = Common::FS::GetEdenPathString(Common::FS::EdenPath::EdenDir);
    if (FILE* f = std::fopen((dir + "/rp4-trace.bin").c_str(), "wb")) {
        std::fwrite(g_buf, sizeof(Rec), count, f);
        std::fclose(f);
    }
    std::set<uint32_t> tids;
    for (size_t i = 0; i < count; ++i) {
        tids.insert(g_buf[i].tid);
    }
    if (FILE* f = std::fopen((dir + "/rp4-trace-threads.txt").c_str(), "w")) {
        std::fprintf(f, "# emit %p\n", reinterpret_cast<const void*>(&Emit));
        for (uint32_t tid : tids) {
            char path[64], name[64] = {};
            std::snprintf(path, sizeof(path), "/proc/self/task/%u/comm", tid);
            if (FILE* c = std::fopen(path, "r")) {
                if (!std::fgets(name, sizeof(name), c)) {
                    name[0] = 0;
                }
                std::fclose(c);
            }
            for (char* p = name; *p; ++p) {
                if (*p == '\n') *p = 0;
            }
            std::fprintf(f, "%u %s\n", tid, name);
        }
        std::fclose(f);
    }
}

void PollThread() {
    for (;;) {
        std::this_thread::sleep_for(std::chrono::milliseconds(200));
        if (PropInt("debug.eden.trace", 0) != 1) {
            continue;
        }
        if (!g_buf) {
            g_buf = static_cast<Rec*>(std::calloc(Capacity, sizeof(Rec)));
            if (!g_buf) return;
        }
        const int secs = PropInt("debug.eden.trace.secs", 10);
        g_index.store(0);
        g_recording.store(true, std::memory_order_release);
        std::this_thread::sleep_for(std::chrono::seconds(secs));
        g_recording.store(false, std::memory_order_release);
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
        size_t n = g_index.load();
        if (n > Capacity) n = Capacity;
        Dump(n);
        while (PropInt("debug.eden.trace", 0) == 1) {
            std::this_thread::sleep_for(std::chrono::milliseconds(500));
        }
    }
}
} // Anonymous namespace

void Emit(Ev ev, uint16_t phase, uint32_t arg) {
    std::call_once(g_once, [] { std::thread(PollThread).detach(); });
    if (!g_recording.load(std::memory_order_acquire)) {
        return;
    }
    const size_t i = g_index.fetch_add(1, std::memory_order_relaxed);
    if (i >= Capacity) {
        return;
    }
    g_buf[i] = Rec{NowNs(), static_cast<uint32_t>(gettid()), static_cast<uint16_t>(ev), phase, arg, 0};
}
#else
void Emit(Ev, uint16_t, uint32_t) {}
#endif

bool PropFlag(const char* name, bool def) {
#ifdef __ANDROID__
    char v[PROP_VALUE_MAX] = {};
    if (__system_property_get(name, v) > 0) {
        return v[0] == '1';
    }
#endif
    (void)name;
    return def;
}

long PropInt(const char* name, long def) {
#ifdef __ANDROID__
    char v[PROP_VALUE_MAX] = {};
    if (__system_property_get(name, v) > 0) {
        return std::strtol(v, nullptr, 0);
    }
#endif
    (void)name;
    return def;
}

uint32_t CodeOffset(const void* addr) {
    return static_cast<uint32_t>(reinterpret_cast<uintptr_t>(addr) - reinterpret_cast<uintptr_t>(&Emit));
}

} // namespace Common::Rp4Trace
