// SPDX-License-Identifier: GPL-3.0-or-later
// rp4-tuning: duplicate colour render targets.

#pragma once

#include "common/common_types.h"
#include "common/rp4_trace.h"
#include "video_core/engines/maxwell_3d.h"

namespace VideoCore {

/// Some games bind one surface to two colour render target slots and write through only one of them, with the
/// other slot's colour mask at 0 (Zelda: Breath of the Wild's G-buffer pass: slots 1+2 and 3+4). On an
/// immediate-mode GPU the masked slot is a no-op. A tile-based GPU keeps a tile buffer per attachment, loads
/// each from the image and writes each back at the end of the tile, so the masked slot's stale copy races
/// with the written one and overwrites or tears it (Mali: 16 px tiles of lost or garbage content).
///
/// Returns the colour render target slots to leave unbound: of two slots with the same surface, the one whose
/// colour mask is 0 (the later one when both are 0). Slots that are both written stay as they are.
/// \p clear_rt >= 0 describes a clear of that slot, which writes only that slot; a pair the clear doesn't
/// touch then keeps the choice made in \p previous, so a clear between draws doesn't change the framebuffer.
/// debug.eden.rtalias=0 turns this off (A/B testing).
inline u32 AliasedRenderTargetDropMask(const Tegra::Engines::Maxwell3D::Regs& regs, s32 clear_rt = -1,
                                       u32 previous = 0) {
    const u32 count = regs.rt_control.count;
    if (count < 2) {
        return 0;
    }
    static const bool enabled = Common::Rp4Trace::PropInt("debug.eden.rtalias", 1) != 0;
    if (!enabled) {
        return 0;
    }
    const auto written = [&](u32 slot) {
        if (clear_rt >= 0) {
            return static_cast<u32>(clear_rt) == slot;
        }
        return (regs.color_mask[regs.color_mask_common ? 0 : slot].raw & 0x1111) != 0;
    };
    u32 drop = 0;
    for (u32 j = 1; j < count && j < Tegra::Engines::Maxwell3D::Regs::NumRenderTargets; ++j) {
        const auto& b = regs.rt[j];
        if ((b.address_low | b.address_high) == 0 || b.format == Tegra::RenderTargetFormat::NONE) {
            continue;
        }
        for (u32 i = 0; i < j; ++i) {
            const auto& a = regs.rt[i];
            if ((drop >> i) & 1 || a.address_low != b.address_low || a.address_high != b.address_high ||
                a.format != b.format || a.width != b.width || a.height != b.height ||
                a.base_layer != b.base_layer || a.depth.Value() != b.depth.Value()) {
                continue;
            }
            const bool keep_previous = clear_rt >= 0 && ((previous >> i) & 1) != 0;
            if (!written(i) && (written(j) || keep_previous)) {
                drop |= 1u << i;
            } else if (!written(j)) {
                drop |= 1u << j;
                break;
            }
        }
    }
    return drop;
}

} // namespace VideoCore
