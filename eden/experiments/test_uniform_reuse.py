"""Exercise the np90 and np91 Vulkan uniform caches with a recycling staging pool."""
from pathlib import Path
import subprocess
import tempfile
import unittest

MOCK = r"""
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <memory>
#include <random>
#include <span>
#include <vector>
using u8 = uint8_t;
using u32 = uint32_t;
using u64 = uint64_t;
using VkBuffer = u64;
using DAddr = u64;
namespace Tegra {
struct MaxwellDeviceMemoryManager {
    std::array<u8, 65536> source{};
    bool direct{};
    unsigned pointers{};
    template<class T>
    T* GetPointer(DAddr addr) {
        assert(addr == expected);
        if (!direct) return nullptr;
        ++reads;
        ++pointers;
        return source.data();
    }
    DAddr expected{};
    unsigned reads{};
    void ReadBlockUnsafe(DAddr addr, u8* dst, size_t n) {
        assert(addr == expected && n <= source.size());
        std::memcpy(dst, source.data(), n);
        ++reads;
    }
};
}
enum class MemoryUsage { Upload };
struct BufferCacheRuntime {
    // CACHE_FIELDS
    bool Rp4StreamUniform(Tegra::MaxwellDeviceMemoryManager&, DAddr, u32);
    struct {
        u64 tick = 1;
        u64 CurrentTick() const { return tick; }
    } scheduler;
    struct Pool {
        struct Ref {
            VkBuffer buffer;
            u64 offset;
            std::span<u8> mapped_span;
        };
        std::vector<std::vector<u8>> storage;
        Ref Request(u32 n, MemoryUsage) {
            storage.emplace_back(n+2, 0x5a);
            return {storage.size(), 256*storage.size(),
                    std::span<u8>(storage.back()).subspan(1,n)};
        }
    } staging_pool;
    u32 binds{};
    VkBuffer bound{};
    u32 length{};
    void BindBuffer(VkBuffer buffer, u32 offset, u32 size) {
        assert(buffer && buffer <= staging_pool.storage.size());
        assert(offset == buffer*256);
        ++binds;
        bound = buffer;
        length = size;
    }
    template<class Bank>
    static void verify_bank(const Bank& bank) {
        std::array<bool, 129> seen{};
        seen.at(bank.spare) = true;
        for (const auto& e : bank.table) {
            if (!e.buffer) continue;
            assert(!seen.at(e.snapshot));
            seen[e.snapshot] = true;
        }
    }
    void verify() {
#ifdef TWO_BANKS
        if (small_uniforms) verify_bank(*small_uniforms);
        if (large_uniforms) verify_bank(*large_uniforms);
#else
        if (uniform_snapshots) verify_bank(*uniform_snapshots);
#endif
        for (const auto& bytes : staging_pool.storage)
            assert(bytes.front() == 0x5a && bytes.back() == 0x5a);
    }
};
// CACHE_BIND
void exercise(u32 mode) {
    BufferCacheRuntime r;
#ifdef TWO_BANKS
    r.reuse_mode = mode;
    if (mode & 1) r.small_uniforms = std::make_unique<BufferCacheRuntime::SmallBank>();
    if (mode & 2) r.large_uniforms = std::make_unique<BufferCacheRuntime::LargeBank>();
#else
    if (mode) r.uniform_snapshots = std::make_unique<BufferCacheRuntime::UniformSnapshots>();
#endif
    Tegra::MaxwellDeviceMemoryManager guest;
    auto& pool = r.staging_pool.storage;
    auto submit = [&] {
        r.verify();
        ++r.scheduler.tick;
        pool.clear(); // all prior bindings are invalid, including reused handles
    };
    auto bind = [&](DAddr address, u32 n) {
        guest.expected = address;
        auto reads = guest.reads;
        auto binds = r.binds;
        auto count = pool.size();
        bool used = r.Rp4StreamUniform(guest, address, n);
        assert(used == (n && n <= 65536 && (mode & (n <= 4096 ? 1 : 2))));
        assert(guest.reads == reads+used && r.binds == binds+used);
        if (!used) {
            assert(pool.size() == count);
            return false;
        }
        const auto& store = pool.at(r.bound-1);
        assert(store.size() >= n+2 && r.length == n);
        assert(std::memcmp(store.data()+1, guest.source.data(), n) == 0);
        return pool.size() == count;
    };
    assert(!bind(1,0) && !bind(1,65537));
    if (mode & 1) {
        assert(!bind(1,4096) && bind(1,4096));
        guest.source[4095] ^= 1;
        assert(bind(1,4095) && !bind(1,4096));
        guest.source[0] ^= 1;
        assert(!bind(1,1) && !bind(1,2));
        assert(bind(1,1) && !bind(2,1)); // address collision
        submit();
        assert(!bind(2,1) && bind(2,1));
        for (u32 i = 0; i < 128; ++i)
            assert(!bind(0x100000000ULL + i*256, 16));
        r.verify();
        for (u32 i = 0; i < 128; ++i)
            assert(bind(0x100000000ULL + i*256, 16));
    } else {
        assert(!bind(0,16));
    }
    guest.direct = true;
    if (mode & 2) {
        assert(!bind(1,65536) && bind(1,65536));
        guest.source.back() ^= 1;
        assert(bind(1,65535) && !bind(1,65536));
        assert(bind(1,4097));
        submit();
        assert(!bind(1,4097));
    } else {
        assert(!bind(1,4097));
    }
    if (mode & 4) {
        unsigned before = guest.pointers;
        assert(!bind(0,4096) && bind(0,4096));
        assert(guest.pointers == before+1);
        assert(!bind(1,4096) && bind(1,4096));
        assert(guest.pointers == before+1); // crossing a guest page
    }
    std::mt19937 random(11);
    for (u32 i = 0; i < 24000 && mode; ++i) {
        if (i%257 == 0) submit();
        guest.direct = i%2;
        DAddr addr = u64(random()%512) * 256 + 0x100000000ULL;
        bool large = (mode & 2) && (!(mode & 1) || i%5 == 0);
        u32 n = large ? random()%61440 + 4097 : random()%4096 + 1;
        bind(addr, n);
        assert(bind(addr,n));
        guest.source[random()%n] ^= 1;
        assert(!bind(addr,n));
    }
    r.verify();
}
int main() {
    exercise(0);
    exercise(1);
#ifdef TWO_BANKS
    for (auto mode : {2,3,5,7}) exercise(mode);
#endif
}
"""


class UniformReuse(unittest.TestCase):
    def test_small(self):
        self.check("np90")

    def test_two_sizes(self):
        self.check("np91")

    def check(self, version):
        diff = Path(__file__).with_name(version + ".patch").read_text()
        code = "\n".join(line[1:] for line in diff.splitlines()
                         if line.startswith("+") and not line.startswith("+++"))
        start = "    struct UniformSnapshots {" if version == "np90" else "    template <u32 slots"
        fields = code[code.index(start):]
        body = code[code.index("bool BufferCacheRuntime::Rp4StreamUniform("):].split("\n}", 1)[0]
        program = MOCK.replace("// CACHE_FIELDS", fields).replace("// CACHE_BIND", body + "\n}")
        if version == "np91":
            program = "#define TWO_BANKS\n" + program
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "check"
            subprocess.run(["clang++", "-std=c++20", "-O1", "-fsanitize=undefined",
                            "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", binary],
                           input=program, text=True, check=True)
            subprocess.run([binary], check=True)


if __name__ == "__main__":
    unittest.main()
