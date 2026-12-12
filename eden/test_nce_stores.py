"""Test the patched ST4 and ST1 visitor against native Arm stores or a scalar reference."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


STUB = r"""
#include <array>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <random>
#if defined(__aarch64__)
#include <arm_neon.h>
#endif
using u8 = uint8_t;
using u64 = uint64_t;
using Vector = std::array<u64, 2>;
using Registers = std::array<Vector, 32>;
template<int N> struct Imm {
    unsigned value;
    template<class T> T ZeroExtend() const { return value; }
    operator unsigned() const { return value; }
};
enum class Vec : unsigned {};
enum class Reg : unsigned { X8=8, SP=31 };
struct Memory {
    std::array<u8, 8192> data;
    unsigned writes = 0;
    bool WriteBlock(u64 addr, const void* bytes, size_t length) {
        if (length > data.size() || addr > data.size() - length) return false;
        ++writes;
        std::memcpy(data.data() + addr, bytes, length);
        return true;
    }
};
struct InterpreterVisitor {
    Memory m_memory;
    Registers regs;
    u64 x8 = 0, sp = 0;
    Vector GetVec(Vec v) { return regs.at(static_cast<size_t>(v)); }
    u64 GetReg(Reg r) { assert(r == Reg::X8); return x8; }
    u64 GetSp() { return sp; }
    bool ST1_sngl_1(bool, Imm<2>, bool, Imm<2>, Reg, Vec);
    bool STx_mult_1(bool, Imm<4>, Imm<2>, Reg, Vec);
};
"""

CHECK = r"""
void reference(u8* output, bool wide, unsigned size, const Vector (&src)[4]) {
#if defined(__aarch64__)
    // The compiler emits native ST4 on Arm. Inputs and outputs here are
    // independent of the visitor's code and guest address calculations.
#define STORE(suffix, bits, count) { \
    uint##bits##x##count##x4_t in; \
    for (unsigned i=0; i<4; ++i) std::memcpy(&in.val[i], &src[i], sizeof(in.val[i])); \
    uint##bits##_t dst[count * 4]; \
    vst4##suffix##_u##bits(dst, in); \
    std::memcpy(output, dst, sizeof(dst)); return; }
    switch (size + 4 * wide) {
        case 0: STORE(, 8, 8)
        case 1: STORE(, 16, 4)
        case 2: STORE(, 32, 2)
        case 4: STORE(q, 8, 16)
        case 5: STORE(q, 16, 8)
        case 6: STORE(q, 32, 4)
        case 7: STORE(q, 64, 2)
        default: assert(false);
    }
#undef STORE
#else
    const unsigned n = 1u << size;
    for (unsigned i=0; i<(wide ? 16u : 8u); i+=n) {
        for (const auto& v : src) {
            std::memcpy(output, reinterpret_cast<const u8*>(&v)+i, n);
            output += n;
        }
    }
#endif
}

int main() {
    InterpreterVisitor v{};
    std::mt19937_64 rng(0x4c000900);
    unsigned cases = 0;
    for (bool wide : {false, true}) {
        for (unsigned size = 0; size < 4; ++size) {
            if (!wide && size == 3) continue;
            for (unsigned first = 0; first < 32; ++first) {
                for (Reg rn : {Reg::X8, Reg::SP}) {
                    for (unsigned dst : {0u, 91u, 4089u, 4096u, 8128u}) {
                        for (auto& reg : v.regs) reg = {rng(),rng()};
                        const auto before = v.regs;
                        Vector src[4];
                        for (unsigned i=0; i<4; ++i) src[i]=before[(first+i)%32];
                        v.m_memory.data.fill(0xa5);
                        auto expected = v.m_memory.data;
                        reference(expected.data()+dst, wide, size, src);
                        const auto sp = v.sp = rn == Reg::SP ? dst : 1024;
                        const auto x8 = v.x8 = rn == Reg::X8 ? dst : 3072;
                        assert(v.STx_mult_1(wide, {0}, {size}, rn, Vec(first)));
                        assert(v.m_memory.data == expected);
                        assert(v.x8 == x8 && v.sp == sp && v.regs == before);
                        ++cases;
                    }
                }
            }
        }
    }
    assert(!v.STx_mult_1(false, {0}, {3}, Reg::SP, Vec(0)));
    for (unsigned op=1; op<16; ++op)
        assert(!v.STx_mult_1(true, {op}, {2}, Reg::X8, Vec(0)));
    v.x8 = 8150;
    assert(!v.STx_mult_1(true, {0}, {2}, Reg::X8, Vec(0)));
    assert(v.m_memory.writes == cases);
    std::printf("%u ST4 comparisons passed\n", cases);
}
"""


SINGLE = r"""
void reference(u8* dst, const Vector& src, unsigned width, unsigned lane) {
#if defined(__aarch64__)
    // Each native lane intrinsic needs an immediate lane index.
    switch (width * 16 + lane) {
@NATIVE_CASES@
        default: assert(false);
    }
#else
    std::memcpy(dst, reinterpret_cast<const u8*>(&src) + width * lane, width);
#endif
}

int main() {
    InterpreterVisitor v{};
    std::mt19937_64 rng(0x4d008105);
    unsigned cases = 0;
    bool used[2][4][2][4]{};
    for (unsigned width : {1u, 2u, 4u, 8u}) {
        for (unsigned lane = 0; lane < 16 / width; ++lane) {
            const bool q = lane >= 8 / width;
            const unsigned op = width == 1 ? 0 : (width == 2 ? 1 : 2);
            const bool s = width < 8 && ((lane * width) & 4);
            const unsigned size = width == 8 ? 1 : (lane * width) % 4;
            assert(!used[q][op][s][size]);
            used[q][op][s][size] = true;
            for (unsigned vt = 0; vt < 32; ++vt) {
                for (Reg rn : {Reg::X8, Reg::SP}) {
                    for (unsigned dst : {0u, 107u, 4095u, 4096u, 8192u-width}) {
                        for (auto& reg : v.regs) reg = {rng(),rng()};
                        const auto before = v.regs;
                        v.m_memory.data.fill(0x6e);
                        auto expected = v.m_memory.data;
                        reference(expected.data()+dst, before[vt], width, lane);
                        const auto sp = v.sp = rn == Reg::SP ? dst : 117;
                        const auto x8 = v.x8 = rn == Reg::X8 ? dst : 981;
                        assert(v.ST1_sngl_1(q, {op}, s, {size}, rn, Vec(vt)));
                        assert(v.m_memory.data == expected);
                        assert(v.x8 == x8 && v.sp == sp && v.regs == before);
                        ++cases;
                    }
                }
            }
        }
    }
    unsigned rejected = 0;
    for (bool q : {false, true})
        for (unsigned op=0; op<4; ++op)
            for (bool s : {false, true})
                for (unsigned size=0; size<4; ++size)
                    if (!used[q][op][s][size]) {
                        v.x8 = 256;
                        assert(!v.ST1_sngl_1(q,{op},s,{size},Reg::X8,Vec(0)));
                        ++rejected;
                    }
    v.x8 = 8191;
    assert(!v.ST1_sngl_1(true,{2},false,{0},Reg::X8,Vec(5)));
    assert(v.m_memory.writes == cases && cases == 9600 && rejected == 34);
    std::printf("%u ST1 comparisons passed, %u reserved encodings rejected\n", cases, rejected);
}
"""


def single_cases():
    for width in (1, 2, 4, 8):
        bits = 8 * width
        for lane in range(16 // width):
            yield f"""        case {16 * width + lane}: {{
            uint{bits}x{16 // width}_t v;
            uint{bits}_t result;
            std::memcpy(&v, &src, sizeof(v));
            vst1q_lane_u{bits}(&result, v, {lane});
            std::memcpy(dst, &result, sizeof(result));
            return;
        }}"""


class StoreTest(unittest.TestCase):
    def test_store_layout(self):
        self.check_visitor('STx_mult_1', CHECK)

    def test_store_lane(self):
        self.check_visitor('ST1_sngl_1', SINGLE.replace('@NATIVE_CASES@', '\n'.join(single_cases())))

    def check_visitor(self, name, check):
        patch = Path(__file__).with_name('rp4-tuning.diff').read_text()
        start = patch.index(f'+bool InterpreterVisitor::{name}(')
        end = patch.index('\n+}\n', start) + 3
        method = '\n'.join(line[1:] for line in patch[start:end].splitlines())
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'store'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++20', '-O2', '-x', 'c++',
                            '-', '-o', exe], input=STUB + method + check, text=True, check=True)
            subprocess.run([exe], check=True)


if __name__ == '__main__':
    unittest.main()
