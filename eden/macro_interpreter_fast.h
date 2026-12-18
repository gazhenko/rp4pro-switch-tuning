// SPDX-FileCopyrightText: Copyright 2026 Eden Emulator Project
// SPDX-License-Identifier: GPL-3.0-or-later

// rp4-tuning (np165 E5): pre-decoded macro interpreter.
//
// ARM64 has no macro JIT, so every LLE macro runs through MacroInterpreterImpl. The original
// re-extracted every BitField of the opcode on every step and kept all state in members. Here
// the code is decoded once when the macro is compiled and the interpreter state lives in locals.
//
// The step function mirrors MacroInterpreterImpl::Step of np164 one to one (branch delay slots,
// annulled branches, the exit delay slot, branches inside delay slots, register 0, the 12-bit
// method address, carry/borrow), so the guest-visible effects (CallMethod sequence, register
// reads, assert messages) are identical. Two things are kept for exactness:
//   * A Send to a macro method (address >= 0xE00) can start another macro, possibly this same
//     cached object, which in np164 clobbered the member state of the running interpreter.
//     That (cold) path writes the locals back to the members before the call and reloads them
//     after it, and a nested run writes its final state back, so the outer run continues from
//     exactly the state np164 would have.
//   * Shifts by a register value (ExtractShiftLeftImmediate/Register) use the amount modulo 32,
//     which is what the AArch64 (and x86) shift instructions the original compiled to do.
// The only difference is for out-of-range reads that are undefined behaviour in np164 (pc past
// the end of the code, parameter index past the end): the same assert is logged, and the run
// stops / reads 0 instead of reading past the end of a vector.

#pragma once

#include <array>
#include <cstddef>
#include <optional>
#include <span>
#include <vector>

#include "common/assert.h"
#include "common/common_types.h"

namespace Tegra::Macro {

struct Rp4DecodedInst {
    u8 operation;       ///< Operation, bits 0..2
    u8 result_operation; ///< ResultOperation, bits 4..6
    u8 alu_operation;   ///< ALUOperation, bits 17..21
    u8 dst;             ///< bits 8..10
    u8 src_a;           ///< bits 11..13
    u8 src_b;           ///< bits 14..16
    u8 bf_src_bit;      ///< bits 17..21
    u8 bf_dst_bit;      ///< bits 27..31
    u8 is_exit;         ///< bit 7
    u8 branch_annul;    ///< bit 5
    u8 branch_not_zero; ///< bit 4 (BranchCondition::NotZero)
    u8 pad;
    u32 immediate;      ///< bits 14..31, sign extended
    u32 bf_mask;        ///< (1 << bf_size) - 1, bf_size = bits 22..26
    u32 branch_target;  ///< word index of base + immediate (mod 2^30, as the byte pc wraps at 2^32)
};

inline Rp4DecodedInst Rp4DecodeMacroWord(u32 raw, u32 word_index) noexcept {
    Rp4DecodedInst inst{};
    inst.operation = static_cast<u8>(raw & 7);
    inst.result_operation = static_cast<u8>((raw >> 4) & 7);
    inst.branch_not_zero = static_cast<u8>((raw >> 4) & 1);
    inst.branch_annul = static_cast<u8>((raw >> 5) & 1);
    inst.is_exit = static_cast<u8>((raw >> 7) & 1);
    inst.dst = static_cast<u8>((raw >> 8) & 7);
    inst.src_a = static_cast<u8>((raw >> 11) & 7);
    inst.src_b = static_cast<u8>((raw >> 14) & 7);
    inst.alu_operation = static_cast<u8>((raw >> 17) & 0x1f);
    inst.bf_src_bit = static_cast<u8>((raw >> 17) & 0x1f);
    inst.bf_dst_bit = static_cast<u8>((raw >> 27) & 0x1f);
    inst.immediate = static_cast<u32>(static_cast<s32>(raw) >> 14);
    const u32 bf_size = (raw >> 22) & 0x1f;
    inst.bf_mask = (u32{1} << bf_size) - 1u;
    inst.branch_target = (word_index + inst.immediate) & 0x3fffffffu;
    return inst;
}

inline std::vector<Rp4DecodedInst> Rp4DecodeMacro(std::span<const u32> code) {
    std::vector<Rp4DecodedInst> decoded(code.size());
    for (size_t i = 0; i < code.size(); ++i) {
        decoded[i] = Rp4DecodeMacroWord(code[i], static_cast<u32>(i));
    }
    return decoded;
}

/// Runs one macro. Self is MacroInterpreterImpl (or a test double) and must provide the np164
/// member state: registers, parameters, delayed_pc, method_address.raw, pc, next_parameter_index,
/// carry_flag, plus decoded and rp4_depth. Engine provides CallMethod(u32, u32, bool) and
/// GetRegisterValue(u32).
template <bool CountInstructions, typename Self, typename Engine>
class Rp4MacroRunner {
public:
    static constexpr u32 MACRO_METHODS_START = 0xE00;

    Rp4MacroRunner(Self& self_, Engine& engine_, std::span<const u32> params) noexcept
        : self{self_}, engine{engine_}, code{self_.decoded.data()},
          code_size{static_cast<u32>(self_.decoded.size())}, param_data{params.data()},
          param_size{params.size()} {}

    u64 Run() {
        ++self.rp4_depth;
        // Reset(): registers zeroed, pc 0, no delayed pc, method address 0, next parameter 1.
        regs[1] = param_data[0];
        while (Step(false)) {
        }
        ASSERT(next_parameter == param_size);
        if (--self.rp4_depth != 0) [[unlikely]] {
            // Nested in a run of this same object: leave our final state in the members, as the
            // member-based interpreter did, for the outer run to pick up.
            StoreToSelf();
        }
        return instructions;
    }

private:
    u32 GetRegister(u32 id) const noexcept {
        return regs[id];
    }

    void SetRegister(u32 id, u32 value) noexcept {
        // Register 0 is hardwired to zero.
        regs[id] = value;
        regs[0] = 0;
    }

    u32 FetchParameter() noexcept {
        ASSERT(next_parameter < param_size);
        if (next_parameter < param_size) [[likely]] {
            return param_data[next_parameter++];
        }
        ++next_parameter;
        return 0;
    }

    void Send(u32 value) {
        const u32 address = method_raw & 0xfffu;
        if (address >= MACRO_METHODS_START) [[unlikely]] {
            SendReentrant(address, value);
            return;
        }
        engine.CallMethod(address, value, true);
        method_raw = (method_raw & ~0xfffu) | ((address + ((method_raw >> 12) & 0x3fu)) & 0xfffu);
    }

    void SendReentrant(u32 address, u32 value) {
        // This may run another macro (maybe this one) and change the engine's macro parameter
        // vector our parameters point into, so hand everything to the members around the call.
        StoreToSelf();
        engine.CallMethod(address, value, true);
        LoadFromSelf();
        const u32 new_address = (method_raw & 0xfffu) + ((method_raw >> 12) & 0x3fu);
        method_raw = (method_raw & ~0xfffu) | (new_address & 0xfffu);
    }

    void StoreToSelf() {
        self.registers = regs;
        self.pc = pc << 2;
        self.delayed_pc = has_delayed_pc ? std::optional<u32>{delayed_pc << 2} : std::nullopt;
        self.method_address.raw = method_raw;
        self.next_parameter_index = static_cast<u32>(next_parameter);
        self.carry_flag = carry;
        if (!params_in_self) {
            self.parameters.assign(param_data, param_data + param_size);
            params_in_self = true;
        }
        param_data = self.parameters.data();
        param_size = self.parameters.size();
    }

    void LoadFromSelf() noexcept {
        regs = self.registers;
        pc = (self.pc >> 2) & 0x3fffffffu;
        has_delayed_pc = self.delayed_pc.has_value();
        delayed_pc = has_delayed_pc ? ((*self.delayed_pc >> 2) & 0x3fffffffu) : 0;
        method_raw = self.method_address.raw;
        next_parameter = self.next_parameter_index;
        carry = self.carry_flag;
        param_data = self.parameters.data();
        param_size = self.parameters.size();
    }

    u32 AluResult(u32 operation, u32 src_a, u32 src_b) noexcept {
        switch (operation) {
        case 0: { // Add
            const u64 result{static_cast<u64>(src_a) + src_b};
            carry = result > 0xffffffff;
            return static_cast<u32>(result);
        }
        case 1: { // AddWithCarry
            const u64 result{static_cast<u64>(src_a) + src_b + (carry ? 1ULL : 0ULL)};
            carry = result > 0xffffffff;
            return static_cast<u32>(result);
        }
        case 2: { // Subtract
            const u64 result{static_cast<u64>(src_a) - src_b};
            carry = result < 0x100000000;
            return static_cast<u32>(result);
        }
        case 3: { // SubtractWithBorrow
            const u64 result{static_cast<u64>(src_a) - src_b - (carry ? 0ULL : 1ULL)};
            carry = result < 0x100000000;
            return static_cast<u32>(result);
        }
        case 8: // Xor
            return src_a ^ src_b;
        case 9: // Or
            return src_a | src_b;
        case 10: // And
            return src_a & src_b;
        case 11: // AndNot
            return src_a & ~src_b;
        case 12: // Nand
            return ~(src_a & src_b);
        default:
            UNIMPLEMENTED_MSG("Unimplemented ALU operation {}", operation);
            return 0;
        }
    }

    void ProcessResult(u32 operation, u32 reg, u32 result) {
        switch (operation) {
        case 0: // IgnoreAndFetch
            SetRegister(reg, FetchParameter());
            break;
        case 1: // Move
            SetRegister(reg, result);
            break;
        case 2: // MoveAndSetMethod
            SetRegister(reg, result);
            method_raw = result;
            break;
        case 3: // FetchAndSend
            SetRegister(reg, FetchParameter());
            Send(result);
            break;
        case 4: // MoveAndSend
            SetRegister(reg, result);
            Send(result);
            break;
        case 5: // FetchAndSetMethod
            SetRegister(reg, FetchParameter());
            method_raw = result;
            break;
        case 6: // MoveAndSetMethodFetchAndSend
            SetRegister(reg, result);
            method_raw = result;
            Send(FetchParameter());
            break;
        default: // 7: MoveAndSetMethodSend
            SetRegister(reg, result);
            method_raw = result;
            Send((result >> 12) & 0b111111);
            break;
        }
    }

    bool Step(bool is_delay_slot) {
        if constexpr (CountInstructions) {
            ++instructions;
        }
        const u32 base = pc;
        if (base >= code_size) [[unlikely]] {
            // np164 asserted this and then read past the end of the code vector.
            ASSERT_MSG(false, "{}", "pc < code.size() * sizeof(u32)");
            return false;
        }
        const Rp4DecodedInst& op = code[base];
        pc = (base + 1) & 0x3fffffffu;

        // Update the program counter if we were delayed
        if (has_delayed_pc) {
            ASSERT(is_delay_slot);
            pc = delayed_pc;
            has_delayed_pc = false;
        }

        switch (op.operation) {
        case 0: { // ALU
            const u32 result = AluResult(op.alu_operation, GetRegister(op.src_a), GetRegister(op.src_b));
            ProcessResult(op.result_operation, op.dst, result);
            break;
        }
        case 1: // AddImmediate
            ProcessResult(op.result_operation, op.dst, GetRegister(op.src_a) + op.immediate);
            break;
        case 2: { // ExtractInsert
            u32 dst = GetRegister(op.src_a);
            u32 src = GetRegister(op.src_b);
            src = (src >> op.bf_src_bit) & op.bf_mask;
            dst &= ~(op.bf_mask << op.bf_dst_bit);
            dst |= src << op.bf_dst_bit;
            ProcessResult(op.result_operation, op.dst, dst);
            break;
        }
        case 3: { // ExtractShiftLeftImmediate
            const u32 dst = GetRegister(op.src_a);
            const u32 src = GetRegister(op.src_b);
            const u32 result = ((src >> (dst & 31)) & op.bf_mask) << op.bf_dst_bit;
            ProcessResult(op.result_operation, op.dst, result);
            break;
        }
        case 4: { // ExtractShiftLeftRegister
            const u32 dst = GetRegister(op.src_a);
            const u32 src = GetRegister(op.src_b);
            const u32 result = ((src >> op.bf_src_bit) & op.bf_mask) << (dst & 31);
            ProcessResult(op.result_operation, op.dst, result);
            break;
        }
        case 5: { // Read
            const u32 result = engine.GetRegisterValue(GetRegister(op.src_a) + op.immediate);
            ProcessResult(op.result_operation, op.dst, result);
            break;
        }
        case 7: { // Branch
            ASSERT_MSG(!is_delay_slot, "Executing a branch in a delay slot is not valid");
            const u32 value = GetRegister(op.src_a);
            const bool taken = op.branch_not_zero ? value != 0 : value == 0;
            if (taken) {
                // Ignore the delay slot if the branch has the annul bit.
                if (op.branch_annul) {
                    pc = op.branch_target;
                    return true;
                }
                delayed_pc = op.branch_target;
                has_delayed_pc = true;
                // Execute one more instruction due to the delay slot.
                return Step(true);
            }
            break;
        }
        default:
            UNIMPLEMENTED_MSG("Unimplemented macro operation {}", u32{op.operation});
            break;
        }

        // An instruction with the Exit flag will not actually
        // cause an exit if it's executed inside a delay slot.
        if (op.is_exit && !is_delay_slot) {
            // Exit has a delay slot, execute the next instruction
            Step(true);
            return false;
        }
        return true;
    }

    Self& self;
    Engine& engine;
    const Rp4DecodedInst* code;
    u32 code_size;
    const u32* param_data;
    size_t param_size;
    std::array<u32, 8> regs{};
    u32 pc = 0;
    u32 delayed_pc = 0;
    u32 method_raw = 0;
    size_t next_parameter = 1;
    u64 instructions = 0;
    bool has_delayed_pc = false;
    bool carry = false;
    bool params_in_self = false;
};

} // namespace Tegra::Macro
