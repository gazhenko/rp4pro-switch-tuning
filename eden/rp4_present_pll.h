// SPDX-FileCopyrightText: Copyright 2026 Eden Emulator Project
// SPDX-License-Identifier: GPL-3.0-or-later

// rp4-tuning (rp4_vsync_pll / debug.eden.vsync_pll): closed-loop present pacing for Target_30 on
// Android 30+. Pure integer math with no Vulkan or OS dependency, so it can be unit-tested
// offline (rp4pro-switch-tuning eden/experiments/test_np164.py).
//
// Model. SurfaceFlinger shows a buffer queued at time c on the first refresh V with
// V - c >= L (the latch cutoff). L is ~16.2 ms on the RP4 Pro most of the time but drops to
// ~8.3..12.6 ms now and then, so a frame queued 26.5 ms before its refresh V_k sometimes showed
// one refresh early, on V_{k-1}, followed by a 50 ms frame. actualPresentTime - c depends only
// on the phase of c modulo the refresh period T and on which refresh took the frame. The loop
// measures the phase from VK_GOOGLE_display_timing feedback (modulo T, so it does not matter
// which refresh a frame landed on) and moves the 2T present grid so that the refresh V_k a
// frame presented on its slot is meant for is `slot + target`.
//
// np166 (E9, debug.eden.pll_dpt, default on): once locked, a paced frame carries
// VkPresentTimeGOOGLE::desiredPresentTime = V_k - T/4, three quarters of a refresh after V_{k-1}
// and a quarter refresh (4.17 ms) before V_k. Empirically on Android 13 SurfaceFlinger (RP4 Pro),
// targeting V_k directly (0 ms margin) sits on the upper hold boundary and ping-pongs frames to
// V_{k+1}, whereas V_k - T/4 keeps ~100x margin below V_k (locked phase error is ~15-35 us) while
// blocking early SurfaceFlinger latch on V_{k-1}. A frame that misses V_k anyway shows on V_{k+1}
// as without the hint, and a frame presented at or after V_{k-1} (or rebased) gets 0. That makes
// room for a later target (29.5 ms): a frame may be up to `target - L` (13.2 ms at L = 16.3 ms)
// late and still make V_k.
//
// np167 (E10): a slip needs SLIP_LATE_FRAMES = 4 of SLIP_WINDOW = 8 frames later than
// target - 18 ms (11.5 ms) past their slot. On the RP4 Pro (BotW, 60 s soak) np166's 2 of 8 at
// 10.5 ms slipped 12 times in 1,938 frames right after an isolated 1-2 frame GPU spike that had
// already recovered: the spike frame missed V_k on its own, then the slip added a 50 ms frame.
// An isolated event (<= 2 spike frames plus 1 catch-up frame, >= 10 frames from the next) puts
// at most 3 late frames in any window, so it never slips now. A guest clock slower than the
// display slips once half the frames of a window run within 1.7 ms of the miss point
// (target - 16.3 ms = 13.2 ms); with frame-time jitter above ~+-0.5 ms some of its frames miss
// V_k before that (np167 simulator).
//
// Sign: presenting d later lowers lat by d. A measured lat above the target (err > 0) moves
// the grid later (+), a lat below it moves the grid earlier (-).
//
// Phase is measured against each frame's grid slot, not against the moment the frame was
// actually presented: a late frame (presented at `ready > slot`) shows on the same refresh as
// an on-time one or on the next, and both give the slot's phase modulo T exactly. Measuring
// against the late call instead reads lateness as phase error and drags the grid earlier,
// which makes the next frames later still.
//
// The slot phase is fixed modulo T, but each slot can sit on either of the two refreshes of a
// 2T period. The lock is taken once LOCK_MIN_FRAMES frames were paced on the unlocked grid,
// and picks the slot that leaves those frames early (they wait for it) by the spread they
// showed, rather than late. When frames drift late anyway (a guest clock a
// bit slower than the display), it moves the grid one refresh later ("slip") once frames
// come within SLIP_MARGIN_US of their refresh: one frame shows for 3 refreshes then,
// instead of frames missing their refresh at random.
#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>

namespace Vulkan::Rp4Pll {

inline constexpr int64_t DEFAULT_REFRESH_NS = 16'661'254; // RP4 Pro panel, measured
inline constexpr int64_t MIN_REFRESH_NS = 16'000'000;
inline constexpr int64_t MAX_REFRESH_NS = 17'500'000;
inline constexpr int64_t REFRESH_TOLERANCE_NS = 250'000;
inline constexpr int64_t MAX_LATENCY_NS = 45'000'000;
inline constexpr int64_t MAX_STEP_NS = 400'000;
inline constexpr int64_t PAUSE_NS = 500'000'000;
inline constexpr int64_t MIN_TARGET_US = 18'000;
inline constexpr int64_t MAX_TARGET_US = 32'000;
inline constexpr int64_t DEFAULT_TARGET_US = 29'500;
/// A frame later than target - SLIP_MARGIN_US past its slot counts toward a slip.
inline constexpr int64_t SLIP_MARGIN_US = 18'000;
inline constexpr int64_t MIN_SLIP_NS = 2'000'000;
inline constexpr uint32_t DRAIN_INTERVAL = 8;
inline constexpr uint32_t SLIP_WINDOW = 8;
/// Late frames (of SLIP_WINDOW) that slip the grid: more than an isolated spike event makes.
inline constexpr uint32_t SLIP_LATE_FRAMES = 4;
inline constexpr size_t RECENT = 8;
inline constexpr uint32_t LOCK_MIN_FRAMES = 4;
inline constexpr size_t RING_SIZE = 32;

/// x modulo m in [0, m), for any sign of x. m > 0.
[[nodiscard]] constexpr int64_t Mod(int64_t x, int64_t m) noexcept {
    const int64_t r = x % m;
    return r < 0 ? r + m : r;
}

/// x modulo t in [-t/2, t/2): the shortest phase shift equivalent to x.
[[nodiscard]] constexpr int64_t Wrap(int64_t x, int64_t t) noexcept {
    const int64_t r = Mod(x, t);
    return r >= t - t / 2 ? r - t : r;
}

/// debug.eden.pll_target_us, clamped to [18 ms, 32 ms], in ns.
[[nodiscard]] constexpr int64_t TargetFromUs(int64_t us) noexcept {
    return std::clamp<int64_t>(us, MIN_TARGET_US, MAX_TARGET_US) * 1000;
}

/// Lateness past a slot that counts toward a slip: target - 18 ms (11.5 ms at the default
/// target, 1.7 ms short of missing V_k at the longest latch cutoff, 16.3 ms), at least 2 ms.
/// np167 simulator, 4 of 8: 11.5 ms slips least on rough frame pacing with spikes (0..12 ms
/// late recovery frames: 76 slips vs 360 at 11.0 ms and 986 at 10.5 ms), 10.5 ms catches a
/// slower, jittery guest clock sooner (29.97 fps +-6 ms: 694 one-refresh frames in 120k vs 1517).
[[nodiscard]] constexpr int64_t SlipFromTarget(int64_t target_ns) noexcept {
    return std::max(target_ns - SLIP_MARGIN_US * 1000, MIN_SLIP_NS);
}

/// A refresh period from the driver (vkGetRefreshCycleDurationGOOGLE), or the RP4 Pro's
/// measured period when it is missing or implausible.
[[nodiscard]] constexpr int64_t InitialRefresh(int64_t driver_ns) noexcept {
    return driver_ns >= MIN_REFRESH_NS && driver_ns <= MAX_REFRESH_NS ? driver_ns
                                                                       : DEFAULT_REFRESH_NS;
}

struct Params {
    int64_t target_ns = DEFAULT_TARGET_US * 1000;
    /// A locked grid moves one refresh later when SLIP_LATE_FRAMES of SLIP_WINDOW frames
    /// arrived more than this after their slot (0 disables; debug.eden.pll_slip_us).
    int64_t slip_ns = SlipFromTarget(DEFAULT_TARGET_US * 1000);
    /// Measure phase against the grid slot (true) or the actual present call (false).
    bool slot_reference = true;
    /// E9: pass desiredPresentTime = slot + target - T/4 on locked, paced frames
    /// (debug.eden.pll_dpt; false sends 0 on every frame, as np164/np165 did).
    bool desired_present = true;
};

/// VkPastPresentationTimingGOOGLE, reduced to the two fields the loop reads.
struct PastTiming {
    uint32_t present_id;
    uint64_t actual_present_ns;
};

struct Entry {
    uint32_t id;
    int64_t slot;  ///< grid slot the frame was paced to (== call for an on-time frame)
    int64_t call;  ///< steady_clock right before vkQueuePresentKHR
    int64_t shift; ///< State::shift_total when the frame was presented
};

struct Stats {
    uint32_t frames = 0;
    uint32_t batches = 0;
    uint32_t samples = 0;
    uint32_t late = 0;
    uint32_t slips = 0;
    uint32_t rebases = 0;
    uint32_t dpt_used = 0; ///< presents sent with desiredPresentTime != 0
    uint32_t dpt_zero = 0; ///< presents sent with desiredPresentTime == 0
    int64_t shift_sum = 0;
    int64_t last_err = 0;
    int64_t last_lat = 0;
};

struct State {
    Params params{};
    int64_t refresh_q8 = DEFAULT_REFRESH_NS << 8; ///< refresh period, 1/256 ns
    int64_t next = 0;                             ///< next grid slot (0 = none)
    int64_t pending_slot = 0;                     ///< slot of the last Deadline()
    int64_t shift_total = 0;                      ///< sum of every phase move of the grid
    int64_t last_actual = 0;
    bool locked = false;
    bool pending_paced = false; ///< the last Deadline() put its frame on the locked grid
    uint32_t present_id = 0;
    uint32_t since_drain = 0;
    uint32_t window_frames = 0;
    uint32_t window_late = 0;
    std::array<int64_t, RECENT> recent{}; ///< ready - slot of the last frames (< 0: early)
    uint32_t recent_n = 0;
    uint32_t recent_pos = 0;
    std::array<Entry, RING_SIZE> ring{};
    Stats stats{};

    [[nodiscard]] int64_t Refresh() const noexcept {
        return (refresh_q8 + 128) >> 8;
    }

    [[nodiscard]] bool Locked() const noexcept {
        return locked;
    }

    /// E9: VkPresentTimeGOOGLE::desiredPresentTime (CLOCK_MONOTONIC ns, the clock of call_ns
    /// and actualPresentTime) for the frame of the last Deadline(), presented at call_ns.
    /// Targets V_k - T/4 (= pending_slot + target_ns - T/4), 4.17 ms below V_k (well clear of
    /// Android 13 SurfaceFlinger's upper V_k hold boundary) and 12.50 ms above V_{k-1}.
    /// Returns 0 when the hint is off, before lock, on a rebased frame, or once call_ns >= V_{k-1}
    /// (already past V_{k-1}, so never risk holding a late frame).
    [[nodiscard]] int64_t DesiredPresentTimeNs(int64_t call_ns) const noexcept {
        if (!params.desired_present || !locked || !pending_paced || pending_slot <= 0) {
            return 0;
        }
        const int64_t t = Refresh();
        const int64_t vk = pending_slot + params.target_ns;
        const int64_t dpt = vk - t / 4;
        const int64_t cutoff = vk - t;
        return dpt > 0 && call_ns < cutoff ? dpt : 0;
    }
};

struct UpdateResult {
    uint32_t samples = 0;
    bool locked_now = false;
    bool adjusted = false;
    int64_t err = 0;        ///< wrapped median phase error, ns
    int64_t shift = 0;      ///< move applied to the grid, ns
    int64_t median_lat = 0; ///< median actualPresentTime - call, ns
};

/// Forget the phase (swapchain recreated, paused > 500 ms). Keeps the refresh estimate.
inline void ResetLock(State& s) noexcept {
    s.locked = false;
    s.pending_paced = false;
    s.next = 0;
    s.pending_slot = 0;
    s.last_actual = 0;
    s.since_drain = 0;
    s.window_frames = 0;
    s.window_late = 0;
    s.recent_n = 0;
    s.recent_pos = 0;
    s.ring = {};
}

inline void Init(State& s, int64_t refresh_ns, const Params& params) noexcept {
    s = State{};
    s.params = params;
    s.refresh_q8 = InitialRefresh(refresh_ns) << 8;
}

/// Call with the time a frame became ready, before Deadline(). Returns true if the lock was
/// dropped because nothing was presented for more than PAUSE_NS.
inline bool CheckPause(State& s, int64_t now) noexcept {
    if (s.next != 0 && now > s.next + PAUSE_NS) {
        ResetLock(s);
        return true;
    }
    return false;
}

/// Read presentation feedback every DRAIN_INTERVAL presents, and on every present until locked.
[[nodiscard]] inline bool ShouldDrain(const State& s) noexcept {
    return !s.locked || s.since_drain >= DRAIN_INTERVAL;
}

/// When to present a frame that is ready at `ready`. The grid advances by 2T per frame; a
/// late frame presents at once and leaves the grid alone. A frame more than 2T off the grid
/// rebases it: to the slot nearest `ready` with the locked phase, or to `ready` when unlocked.
inline int64_t Deadline(State& s, int64_t ready) noexcept {
    const int64_t t = s.Refresh();
    const int64_t period = 2 * t;
    const bool rebase = s.next == 0 || ready > s.next + period || s.next > ready + period;
    if (rebase) {
        const int64_t old = s.next;
        if (s.locked && s.next != 0) {
            const int64_t off = Mod(ready - s.next, t);
            // Snap backward onto the locked phase so a late rebase presents immediately
            // rather than sleeping into the future and creating a 4-refresh (66.7 ms) stall.
            s.next = ready - off;
        } else {
            s.next = ready;
        }
        if (old != 0) {
            s.shift_total += s.next - old;
        }
        s.window_frames = 0;
        s.window_late = 0;
        s.recent_n = 0;
        ++s.stats.rebases;
    }
    const int64_t slot = s.next;
    s.pending_slot = slot;
    // Never hold a rebased recovery frame in SurfaceFlinger with a future desiredPresentTime.
    s.pending_paced = s.locked && !rebase;
    s.next += period;
    ++s.stats.frames;
    if (ready > slot) {
        ++s.stats.late;
    }
    if (!rebase) {
        // A rebased frame's offset says nothing about when frames arrive (0 by construction).
        s.recent[s.recent_pos] = ready - slot;
        s.recent_pos = (s.recent_pos + 1) % RECENT;
        s.recent_n = std::min<uint32_t>(s.recent_n + 1, RECENT);
    }
    if (s.locked && s.params.slip_ns > 0) {
        if (ready > slot + s.params.slip_ns) {
            ++s.window_late;
        }
        if (++s.window_frames >= SLIP_WINDOW) {
            if (s.window_late >= SLIP_LATE_FRAMES) {
                // Half the window came close to missing its refresh: give frames one more. One
                // frame shows for 3 refreshes now instead of frames missing theirs at random. An
                // isolated spike (<= 3 late frames) never gets here: it already missed or
                // recovered on its own.
                s.next += t;
                s.shift_total += t;
                ++s.stats.slips;
            }
            s.window_frames = 0;
            s.window_late = 0;
        }
    }
    return std::max(ready, slot);
}

/// Call right before vkQueuePresentKHR with the time of the call and the desiredPresentTime
/// it passes (State::DesiredPresentTimeNs). Returns the presentID.
inline uint32_t RecordPresent(State& s, int64_t call_ns, int64_t desired_ns = 0) noexcept {
    if (++s.present_id == 0) {
        s.present_id = 1;
    }
    s.ring[s.present_id % RING_SIZE] = Entry{
        .id = s.present_id,
        .slot = s.pending_slot != 0 ? s.pending_slot : call_ns,
        .call = call_ns,
        .shift = s.shift_total,
    };
    ++s.since_drain;
    if (desired_ns > 0) {
        ++s.stats.dpt_used;
    } else {
        ++s.stats.dpt_zero;
    }
    return s.present_id;
}

namespace Detail {
template <size_t N>
[[nodiscard]] int64_t LowerMedian(std::array<int64_t, N>& v, size_t n) noexcept {
    const auto mid = v.begin() + static_cast<std::ptrdiff_t>((n - 1) / 2);
    std::nth_element(v.begin(), mid, v.begin() + static_cast<std::ptrdiff_t>(n));
    return *mid;
}
} // namespace Detail

/// Feed a batch from vkGetPastPresentationTimingGOOGLE (in present order).
inline UpdateResult Update(State& s, const PastTiming* past, size_t count) noexcept {
    UpdateResult r{};
    s.since_drain = 0;
    std::array<int64_t, RING_SIZE> errs{};
    std::array<int64_t, RING_SIZE> lats{};
    size_t n = 0;
    for (size_t i = 0; i < count; ++i) {
        const int64_t actual = static_cast<int64_t>(past[i].actual_present_ns);
        if (actual <= 0) {
            continue;
        }
        // Refresh period from stamps 1..8 refreshes apart (EMA, 1/16 per pair).
        if (s.last_actual > 0 && actual > s.last_actual) {
            const int64_t t = s.Refresh();
            const int64_t gap = actual - s.last_actual;
            const int64_t k = (gap + t / 2) / t;
            const int64_t miss = gap - k * t;
            if (k >= 1 && k <= 8 && miss < REFRESH_TOLERANCE_NS && miss > -REFRESH_TOLERANCE_NS) {
                const int64_t measured_q8 = (gap << 8) / k;
                s.refresh_q8 = std::clamp<int64_t>((15 * s.refresh_q8 + measured_q8 + 8) / 16,
                                                   MIN_REFRESH_NS << 8, MAX_REFRESH_NS << 8);
            }
        }
        s.last_actual = std::max(s.last_actual, actual);

        const uint32_t id = past[i].present_id;
        Entry& e = s.ring[id % RING_SIZE];
        if (id == 0 || e.id != id || e.call <= 0) {
            continue;
        }
        const int64_t lat = actual - e.call;
        const int64_t ref = s.params.slot_reference ? e.slot : e.call;
        const int64_t moved = s.shift_total - e.shift;
        e.id = 0;
        if (lat <= 0 || lat >= MAX_LATENCY_NS || n >= RING_SIZE) {
            continue;
        }
        lats[n] = lat;
        // Error of today's grid: the frame's error less what the grid moved since.
        errs[n] = (actual - ref) - s.params.target_ns - moved;
        ++n;
    }
    if (n == 0) {
        return r;
    }
    const int64_t t = s.Refresh();
    // Phase is circular: gather every error within half a refresh of the first before the
    // median, so samples on both sides of +-T/2 don't average out to the opposite phase.
    const int64_t center = Wrap(errs[0], t);
    for (size_t i = 0; i < n; ++i) {
        errs[i] = center + Wrap(errs[i] - center, t);
    }
    const int64_t err = Wrap(Detail::LowerMedian(errs, n), t);
    r.samples = static_cast<uint32_t>(n);
    r.err = err;
    r.median_lat = Detail::LowerMedian(lats, n);
    if (!s.locked && s.recent_n < LOCK_MIN_FRAMES) {
        // Too few frames to tell where they arrive relative to the grid: keep reading.
    } else if (!s.locked) {
        // Of the moves equivalent to err (mod T), take the smallest that leaves the recent
        // frames' median arrival (phi) before the slot by their spread above the median
        // (guard): shift in [phi + guard, phi + guard + T).
        std::array<int64_t, RECENT> recent = s.recent;
        const int64_t latest = *std::max_element(recent.begin(), recent.begin() + s.recent_n);
        const int64_t phi = std::clamp<int64_t>(Detail::LowerMedian(recent, s.recent_n), -t, t);
        const int64_t guard = std::clamp<int64_t>(latest - phi, 0, t / 2);
        const int64_t shift = phi + guard + Mod(err - phi - guard, t);
        if (s.next != 0) {
            s.next += shift;
        }
        s.shift_total += shift;
        s.locked = true;
        s.window_frames = 0;
        s.window_late = 0;
        r.locked_now = true;
        r.shift = shift;
    } else if (n >= 2) {
        const int64_t step = std::clamp<int64_t>(err / 4, -MAX_STEP_NS, MAX_STEP_NS);
        s.next += step;
        s.shift_total += step;
        r.adjusted = true;
        r.shift = step;
    }
    ++s.stats.batches;
    s.stats.samples += r.samples;
    s.stats.shift_sum += r.shift;
    s.stats.last_err = err;
    s.stats.last_lat = r.median_lat;
    return r;
}

} // namespace Vulkan::Rp4Pll
