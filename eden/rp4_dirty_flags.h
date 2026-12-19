// SPDX-FileCopyrightText: Copyright 2026 Eden Emulator Project
// SPDX-License-Identifier: GPL-3.0-or-later

// rp4-tuning (np165 E4): Maxwell3D dirty flags as four plain 64-bit words.
//
// Drop-in replacement for the std::bitset<256> the state trackers used: same indexing, same
// proxy-reference semantics for operator[], set()/reset()/flip()/test()/any()/none()/count() and
// the bitwise compound operators. SetFast() is the branchless OR the register write path uses.
// Every bit, bit 0 (Dirty::NullEntry) included, behaves exactly as it did with std::bitset: the
// old ProcessDirtyRegisters also set bit table[method] unconditionally, so bit 0 was set by every
// register that has no dirty flag, and SetFast keeps doing that.

#pragma once

#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>

// rp4-tuning (np168 E12): the per-register-write accessors must never be outlined (a call per
// method write). Compile-time only: no behaviour change, so there is no property for it.
#if defined(__GNUC__) || defined(__clang__)
#define RP4_DIRTY_FLAGS_INLINE [[gnu::always_inline]]
#else
#define RP4_DIRTY_FLAGS_INLINE
#endif

namespace Tegra::Engines {

class Rp4DirtyFlags {
public:
    static constexpr std::size_t NUM_BITS = 256;
    static constexpr std::size_t NUM_WORDS = NUM_BITS / 64;

    class reference {
    public:
        RP4_DIRTY_FLAGS_INLINE constexpr reference(std::uint64_t* word_, std::uint64_t mask_) noexcept
            : word{word_}, mask{mask_} {}
        constexpr reference(const reference&) noexcept = default;

        RP4_DIRTY_FLAGS_INLINE constexpr reference& operator=(bool value) noexcept {
            if (value) {
                *word |= mask;
            } else {
                *word &= ~mask;
            }
            return *this;
        }
        constexpr reference& operator=(const reference& other) noexcept {
            return operator=(static_cast<bool>(other));
        }
        RP4_DIRTY_FLAGS_INLINE constexpr operator bool() const noexcept {
            return (*word & mask) != 0;
        }
        constexpr bool operator~() const noexcept {
            return (*word & mask) == 0;
        }
        constexpr reference& flip() noexcept {
            *word ^= mask;
            return *this;
        }

    private:
        std::uint64_t* word;
        std::uint64_t mask;
    };

    constexpr Rp4DirtyFlags() noexcept = default;

    /// Branchless set of one bit. bit is a u8, so it is always in range.
    RP4_DIRTY_FLAGS_INLINE constexpr void SetFast(std::uint8_t bit) noexcept {
        words[bit >> 6] |= std::uint64_t{1} << (bit & 63);
    }

    RP4_DIRTY_FLAGS_INLINE constexpr reference operator[](std::size_t pos) noexcept {
        return reference{&words[pos >> 6], std::uint64_t{1} << (pos & 63)};
    }
    RP4_DIRTY_FLAGS_INLINE constexpr bool operator[](std::size_t pos) const noexcept {
        return ((words[pos >> 6] >> (pos & 63)) & 1) != 0;
    }
    constexpr bool test(std::size_t pos) const noexcept {
        return operator[](pos);
    }

    constexpr Rp4DirtyFlags& set() noexcept {
        for (auto& word : words) {
            word = ~std::uint64_t{0};
        }
        return *this;
    }
    constexpr Rp4DirtyFlags& set(std::size_t pos, bool value = true) noexcept {
        operator[](pos) = value;
        return *this;
    }
    constexpr Rp4DirtyFlags& reset() noexcept {
        for (auto& word : words) {
            word = 0;
        }
        return *this;
    }
    constexpr Rp4DirtyFlags& reset(std::size_t pos) noexcept {
        operator[](pos) = false;
        return *this;
    }
    constexpr Rp4DirtyFlags& flip() noexcept {
        for (auto& word : words) {
            word = ~word;
        }
        return *this;
    }
    constexpr Rp4DirtyFlags& flip(std::size_t pos) noexcept {
        words[pos >> 6] ^= std::uint64_t{1} << (pos & 63);
        return *this;
    }

    constexpr bool any() const noexcept {
        return (words[0] | words[1] | words[2] | words[3]) != 0;
    }
    constexpr bool none() const noexcept {
        return !any();
    }
    constexpr bool all() const noexcept {
        return (words[0] & words[1] & words[2] & words[3]) == ~std::uint64_t{0};
    }
    constexpr std::size_t count() const noexcept {
        std::size_t result = 0;
        for (const auto word : words) {
            result += static_cast<std::size_t>(std::popcount(word));
        }
        return result;
    }
    static constexpr std::size_t size() noexcept {
        return NUM_BITS;
    }

    constexpr Rp4DirtyFlags& operator|=(const Rp4DirtyFlags& rhs) noexcept {
        for (std::size_t i = 0; i < NUM_WORDS; ++i) {
            words[i] |= rhs.words[i];
        }
        return *this;
    }
    constexpr Rp4DirtyFlags& operator&=(const Rp4DirtyFlags& rhs) noexcept {
        for (std::size_t i = 0; i < NUM_WORDS; ++i) {
            words[i] &= rhs.words[i];
        }
        return *this;
    }
    constexpr Rp4DirtyFlags& operator^=(const Rp4DirtyFlags& rhs) noexcept {
        for (std::size_t i = 0; i < NUM_WORDS; ++i) {
            words[i] ^= rhs.words[i];
        }
        return *this;
    }
    constexpr Rp4DirtyFlags operator~() const noexcept {
        Rp4DirtyFlags result{*this};
        return result.flip();
    }
    friend constexpr Rp4DirtyFlags operator|(Rp4DirtyFlags lhs, const Rp4DirtyFlags& rhs) noexcept {
        return lhs |= rhs;
    }
    friend constexpr Rp4DirtyFlags operator&(Rp4DirtyFlags lhs, const Rp4DirtyFlags& rhs) noexcept {
        return lhs &= rhs;
    }
    friend constexpr Rp4DirtyFlags operator^(Rp4DirtyFlags lhs, const Rp4DirtyFlags& rhs) noexcept {
        return lhs ^= rhs;
    }
    friend constexpr bool operator==(const Rp4DirtyFlags&, const Rp4DirtyFlags&) noexcept = default;

    std::array<std::uint64_t, NUM_WORDS> words{};
};

} // namespace Tegra::Engines
