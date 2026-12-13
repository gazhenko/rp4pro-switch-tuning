"""Compare the np94 fast paths to individual DMA and Maxwell writes."""
from pathlib import Path
import subprocess
import tempfile
import unittest


def additions(file):
    patch = Path(__file__).with_name('np94.patch').read_text()
    section = patch.split('+++ b/src/video_core/' + file + '\n')[1].split('diff --git')[0]
    return '\n'.join(line[1:] for line in section.splitlines() if line.startswith('+'))


def exercise(body):
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / 'test'
        subprocess.run(['c++', '-std=c++20', '-O2', '-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all', '-x', 'c++', '-o', str(binary), '-'],
                       input=HEADER + body, text=True, check=True)
        subprocess.run([str(binary)], check=True)


HEADER = r"""
#include <algorithm>
#include <array>
#include <bitset>
#include <cassert>
#include <cstdint>
#include <random>
#include <span>
#include <vector>
using u32 = uint32_t;
using Writes = std::vector<std::pair<u32, u32>>;
std::mt19937 rng{93};
"""


class CommandBatch(unittest.TestCase):
    def test_registers(self):
        code = additions('engines/maxwell_3d.cpp')
        flags = code[code.index('namespace {'):code.index('    static const bool batch')]
        drain = code[code.index('    if (batch)'):]
        exercise(r"""
struct Maxwell3D {
    struct Regs {
        enum class ShadowRamControl {Track, TrackWithFilter, Replay, Passthrough};
        ShadowRamControl shadow_ram_control{};
        std::array<u32, 3584> reg_array{};
    } regs, shadow_state;
    struct DirtyState {
        using Flags = std::bitset<256>;
        Flags flags;
        std::array<std::array<uint8_t, 3584>, 2> tables{};
    } dirty;
    Writes method_sink;
    void drain();
};
""" + flags + r"""
void Maxwell3D::drain() {
    auto control = shadow_state.shadow_ram_control;
    const bool batch = true;
""" + drain + r"""
    assert(false);
}
int main() {
    Maxwell3D device;
    for (auto& table : device.dirty.tables)
        for (auto& id : table) id = rng();
    device.dirty.tables[0][0] = 255;
    device.dirty.tables[1][0] = 0;
    for (unsigned test = 0; test < 10000; ++test) {
        auto mode = test % 4;
        device.shadow_state.shadow_ram_control =
            static_cast<Maxwell3D::Regs::ShadowRamControl>(mode);
        device.dirty.flags.reset();
        device.dirty.flags.set(rng() % 256);
        auto expected = device;
        if (test % 17) {
            // These identical-value writes must mark both flags.
            device.method_sink.emplace_back(0, device.regs.reg_array[0]);
            device.method_sink.emplace_back(0, device.regs.reg_array[0]);
            for (unsigned i = rng() % 128; i; --i)
                device.method_sink.emplace_back(rng() % 3584, rng());
        }
        for (auto [m, v] : device.method_sink) {
            if (mode <= 1) expected.shadow_state.reg_array[m] = v;
            if (mode == 2) v = expected.shadow_state.reg_array[m];
            expected.regs.reg_array[m] = v;
            for (auto& tab : expected.dirty.tables) expected.dirty.flags[tab[m]] = true;
        }
        device.drain();
        assert(device.method_sink.empty());
        assert(device.dirty.flags == expected.dirty.flags);
        assert(device.regs.reg_array == expected.regs.reg_array);
        assert(device.shadow_state.reg_array == expected.shadow_state.reg_array);
    }
}
""")

    def test_dma(self):
        code = additions('dma_pusher.cpp')
        loop = code[code.index('            if (batch &&'):]
        exercise(r"""
struct Header {u32 argument;};
struct Channel {
    std::bitset<65535> execution_mask;
    Writes method_sink;
    bool operator==(const Channel&) const = default;
};
struct State {
    u32 method, subchannel, method_count;
    uint64_t dma_word_offset{};
    bool is_last_call{}, non_incrementing{};
    bool operator==(const State&) const = default;
};
struct Machine {
    State dma_state{};
    std::array<Channel, 2> engines;
    bool dma_increment_once{};
    Writes executed;
    bool operator==(const Machine&) const = default;

    void run(std::span<const Header> commands, bool batch) {
        constexpr u32 non_puller_methods = 64;
        Channel* subchannels[] = {&engines[0], &engines[1]};
        size_t index = 0;
        while (index < commands.size() && dma_state.method_count &&
               !dma_state.non_incrementing) {
""" + loop + r"""
            u32 value = commands[index].argument;
            dma_state.dma_word_offset = u32(index * sizeof(u32));
            dma_state.is_last_call = dma_state.method_count <= 1;
            auto& ch = engines[dma_state.subchannel];
            auto m = dma_state.method;
            if (m < non_puller_methods || ch.execution_mask[m]) {
                for (auto entry : ch.method_sink) executed.push_back(entry);
                ch.method_sink.clear();
                executed.emplace_back(m, value);
                executed.emplace_back(u32(dma_state.dma_word_offset), dma_state.is_last_call);
                dma_state.subchannel ^= 1;
            } else {
                ch.method_sink.emplace_back(m, value);
            }
            dma_state.method++;
            dma_state.non_incrementing |= dma_increment_once;
            dma_state.method_count--;
            index++;
        }
    }
};
int main() {
    Machine fast, reference;
    for (auto& ch : fast.engines)
        for (unsigned i = 0; i < 8192; ++i) ch.execution_mask[i] = rng() % 8 == 0;
    reference = fast;
    for (unsigned test = 0; test < 20000; ++test) {
        u32 n = (test % 200 == 0) ? 8191 : rng() % 127;
        fast.dma_state = reference.dma_state =
            State{u32(rng() % ((test % 3) ? 8192 : 70)), u32(rng() % 2), n};
        fast.dma_increment_once = reference.dma_increment_once = test % 9 == 0;
        std::vector<Header> words(n);
        for (auto& w : words) w.argument = rng();
        for (auto rest = std::span(words); !rest.empty();) {
            auto chunk = rest.first(std::min<size_t>(rest.size(), 1 + rng() % 81));
            fast.run(chunk, true);
            reference.run(chunk, false);
            assert(fast == reference);
            rest = rest.subspan(chunk.size());
        }
        fast.executed.clear();
        reference.executed.clear();
    }
}
""")


if __name__ == '__main__':
    unittest.main()
