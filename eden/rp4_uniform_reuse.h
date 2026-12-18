// SPDX-FileCopyrightText: Copyright 2026 Eden Emulator Project
// SPDX-License-Identifier: GPL-3.0-or-later

// rp4-tuning (np165 E8): re-binding uniform data that is already in the stream/staging ring.
//
// Rp4UniformDrawDedup (E8a, default on, debug.eden.ubo_intradraw=0 turns it off): while one draw
// binds its stages' uniform buffers, a streamed uniform range that an earlier stage of the same
// draw already streamed (same device address, at least as large, same scheduler tick) is bound to
// the bytes copied for that stage instead of being copied again. Nothing between the stage binds
// of one draw writes guest memory from the GPU thread, so the bytes are the ones a second copy
// would produce.
//
// Rp4UniformReuseCache (E8b, opt-in rp4_ubo_reuse / debug.eden.ubo_reuse): np91's small-range
// table across draws. A hit requires the same address, a range at most as large and the same
// scheduler tick, and the whole range compared equal to current guest memory (directly when it
// fits in one page, else through a fresh copy), so the bound bytes are always identical to what
// a fresh copy would hold. Entries are also dropped on guest writes and every frame.

#pragma once

#include <array>
#include <cstddef>
#include <cstring>
#include <memory>

#include "common/common_types.h"

namespace VideoCommon {

template <typename BufferHandle>
class Rp4UniformDrawDedup {
public:
    static constexpr u32 MAX_ENTRIES = 16;

    struct Entry {
        DAddr device_addr;
        u32 size;
        u32 offset;
        u64 tick;
        BufferHandle buffer;
    };

    void Begin() noexcept {
        count = 0;
        active = true;
    }

    void End() noexcept {
        count = 0;
        active = false;
    }

    [[nodiscard]] bool Active() const noexcept {
        return active;
    }

    [[nodiscard]] const Entry* Find(DAddr device_addr, u32 size, u64 tick) const noexcept {
        for (u32 i = 0; i < count; ++i) {
            const Entry& entry = entries[i];
            if (entry.device_addr == device_addr && entry.size >= size && entry.tick == tick) {
                return &entry;
            }
        }
        return nullptr;
    }

    void Record(DAddr device_addr, u32 size, u64 tick, BufferHandle buffer, u32 offset) noexcept {
        if (!active || count >= MAX_ENTRIES) {
            return;
        }
        entries[count++] = Entry{device_addr, size, offset, tick, buffer};
    }

private:
    std::array<Entry, MAX_ENTRIES> entries{};
    u32 count = 0;
    bool active = false;
};

template <typename BufferHandle>
class Rp4UniformReuseCache {
public:
    static constexpr u32 SLOTS = 128;
    static constexpr u32 MAX_SIZE = 4096;
    static constexpr u64 PAGE_SIZE = 4096;

    struct Entry {
        BufferHandle buffer{};
        u64 tick{};
        DAddr address{};
        u32 offset{};
        u32 size{};
        u32 snapshot{};
        bool valid{};
    };

    struct Binding {
        BufferHandle buffer;
        u32 offset;
    };

    Rp4UniformReuseCache() {
        for (u32 i = 0; i < SLOTS; ++i) {
            table[i].snapshot = i;
        }
    }

    static constexpr bool Eligible(u32 size) noexcept {
        return size != 0 && size <= MAX_SIZE;
    }

    /// Looks up [address, address + size). guest_page_ptr is the host pointer of address when
    /// the range lies in one mapped page (nullptr otherwise); read(dst) copies the range from
    /// guest memory. allocate(size) returns {buffer, offset, mapped pointer} of a new upload.
    /// Returns where the range is bound from.
    template <typename ReadFn, typename AllocFn>
    Binding Bind(DAddr address, u32 size, u64 tick, const u8* guest_page_ptr, ReadFn&& read,
                 AllocFn&& allocate) {
        Entry& entry = table[Index(address)];
        const bool candidate =
            entry.valid && entry.tick == tick && entry.address == address && entry.size >= size;
        u8* const fresh = bytes[spare].data();
        const u8* current = guest_page_ptr;
        if (!current) {
            read(fresh);
            current = fresh;
        }
        if (candidate) {
            if (std::memcmp(bytes[entry.snapshot].data(), current, size) == 0) {
                ++hits;
                return Binding{entry.buffer, entry.offset};
            }
            ++mismatches;
        }
        ++misses;
        if (current != fresh) {
            std::memcpy(fresh, current, size);
        }
        const auto upload = allocate(size);
        std::memcpy(upload.mapped, fresh, size);
        // The fresh bytes become this entry's snapshot; its old snapshot buffer is the new spare.
        const u32 old_snapshot = entry.snapshot;
        entry.snapshot = spare;
        spare = old_snapshot;
        entry.buffer = upload.buffer;
        entry.tick = tick;
        entry.address = address;
        entry.offset = upload.offset;
        entry.size = size;
        entry.valid = true;
        return Binding{upload.buffer, upload.offset};
    }

    void InvalidateRange(DAddr address, u64 size) noexcept {
        const DAddr end = address + size;
        for (Entry& entry : table) {
            if (entry.valid && entry.address < end && address < entry.address + entry.size) {
                entry.valid = false;
            }
        }
    }

    void InvalidateAll() noexcept {
        for (Entry& entry : table) {
            entry.valid = false;
        }
    }

    u64 hits = 0;
    u64 misses = 0;
    u64 mismatches = 0;

private:
    static u32 Index(DAddr address) noexcept {
        const u64 key = (address >> 8) ^ (address >> 15) ^ (address >> 22) ^ (address >> 29);
        return static_cast<u32>(key & (SLOTS - 1));
    }

    std::array<Entry, SLOTS> table{};
    std::array<std::array<u8, MAX_SIZE>, SLOTS + 1> bytes{};
    u32 spare = SLOTS;
};

} // namespace VideoCommon
