// SPDX-License-Identifier: GPL-3.0-or-later
// rp4-tuning (debug.eden.dl_cached): download staging buffers may sit in CPU-cached, non-coherent
// memory. A reader of downloaded data calls this after the GPU finished writing it and before the
// first CPU read. Runtimes without the hook (OpenGL) do nothing.

#pragma once

namespace VideoCommon {

template <typename Runtime, typename Map>
inline void Rp4InvalidateDownload(Runtime& runtime, const Map& map) {
    if constexpr (requires { runtime.Rp4InvalidateDownload(map); }) {
        runtime.Rp4InvalidateDownload(map);
    }
}

} // namespace VideoCommon
