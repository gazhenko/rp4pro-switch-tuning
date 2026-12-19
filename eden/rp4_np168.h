// SPDX-FileCopyrightText: Copyright 2026 Eden Emulator Project
// SPDX-License-Identifier: GPL-3.0-or-later

// rp4-tuning (np168): GPU-thread per-draw cost cuts. Every one is on by default and has an Android
// debug property that turns it off ("0"), which restores the np167 behaviour of that path exactly.
// Each property is read once, the first time its path runs (setprop before starting the game).
//
//   E11 debug.eden.worker_draws      hand recorded draws to VulkanWorker every N draws (power of two,
//                                    8..128, default 32); 0 or 4 = np167 (every 4 draws)
//   E12 debug.eden.fast_tickwork     GPU::TickWork returns without the mutex when nothing is queued
//       debug.eden.rt_alias_gate     one AliasedRenderTargetDropMask per draw, shared by the pipeline
//                                    key and the texture cache
//       debug.eden.usage_reset_range per-frame usage-tracker reset clears only the touched pages
//       debug.eden.fast_settings     per-frame copies of the settings read on every draw
//   E13 debug.eden.ubo_faststream    streamed uniform buffers skip the host-buffer lookup
//   E14 debug.eden.fast_desc         TIC / TSC entries and texture handles read through cached host
//                                    page pointers (validated by the GPU / device mapping epoch)
//   E15 debug.eden.fast_cbuf_flush   FlushCaching hands its page list to the caches without a heap
//                                    copy, one lock per cache for all ranges
//   E16 debug.eden.fast_vtx          vertex / index bindings skip SynchronizeBuffer and usage marking
//                                    when nothing in their range can have changed

#pragma once

#include "common/common_types.h"
#include "common/rp4_trace.h"

namespace VideoCommon::Rp4Np168 {

namespace detail {
inline bool On(const char* name) {
    return Common::Rp4Trace::PropFlag(name, true);
}
} // namespace detail

/// E11: draws per VulkanWorker hand-off, minus one (a CHECK_MASK). 3 = np167.
[[nodiscard]] inline u32 WorkerDrawMask() {
    static const u32 mask = [] {
        const long v = Common::Rp4Trace::PropInt("debug.eden.worker_draws", 32);
        if (v == 0 || v == 4) {
            return u32{3};
        }
        if (v >= 8 && v <= 128 && (v & (v - 1)) == 0) {
            return static_cast<u32>(v - 1);
        }
        return u32{31};
    }();
    return mask;
}

[[nodiscard]] inline bool FastTickWork() {
    static const bool on = detail::On("debug.eden.fast_tickwork");
    return on;
}
[[nodiscard]] inline bool RtAliasGate() {
    static const bool on = detail::On("debug.eden.rt_alias_gate");
    return on;
}
[[nodiscard]] inline bool UsageResetRange() {
    static const bool on = detail::On("debug.eden.usage_reset_range");
    return on;
}
[[nodiscard]] inline bool FastSettings() {
    static const bool on = detail::On("debug.eden.fast_settings");
    return on;
}
[[nodiscard]] inline bool UboFastStream() {
    static const bool on = detail::On("debug.eden.ubo_faststream");
    return on;
}
[[nodiscard]] inline bool FastDesc() {
    static const bool on = detail::On("debug.eden.fast_desc");
    return on;
}
[[nodiscard]] inline bool FastCbufFlush() {
    static const bool on = detail::On("debug.eden.fast_cbuf_flush");
    return on;
}
[[nodiscard]] inline bool FastVtx() {
    static const bool on = detail::On("debug.eden.fast_vtx");
    return on;
}

} // namespace VideoCommon::Rp4Np168
