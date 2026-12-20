#!/usr/bin/env python3
"""Resilient 1-hour SurfaceFlinger frame-time & telemetry recorder for Eden RP4.

Polls `dumpsys SurfaceFlinger --latency <layer>` every ~0.75 s (well inside the
128-frame ~4.2 s SF ring buffer), never discards prior data on transient gaps,
flushes raw frame intervals + telemetry incrementally to disk, and writes both
rolling per-minute stats and a final summary.json with exact p50/p90/p95/p99.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

PKG = os.environ.get("EDEN_PKG", "dev.eden.eden_emulator.rp4")
STOP = False


def on_signal(signum, _frame):
    global STOP
    STOP = True


signal.signal(signal.SIGINT, on_signal)
signal.signal(signal.SIGTERM, on_signal)


def sh(cmd, timeout=5.0):
    try:
        r = subprocess.run(
            ["adb", "shell", cmd],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return r.stdout
    except Exception:
        return ""


def find_layer():
    for _ in range(6):
        out = sh("dumpsys SurfaceFlinger --list", timeout=5.0)
        for line in out.splitlines():
            if line.startswith(f"SurfaceView[{PKG}") and "(BLAST)" in line:
                return line.strip()
        time.sleep(0.5)
    return None


def poll_presents(layer_name):
    out = sh(f"dumpsys SurfaceFlinger --latency '{layer_name}'", timeout=4.0)
    times = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) == 3 and parts[1].isdigit():
            actual = int(parts[1])
            if 0 < actual < (1 << 62):
                times.append(actual)
    return sorted(set(times))


def poll_telemetry():
    cmd = f"""
        pid=$(pidof {PKG} 2>/dev/null | awk '{{print $1}}')
        pid=${{pid:-0}}
        gpu=$(cat /sys/module/ged/parameters/gpu_loading 2>/dev/null || echo -1)
        clk=$(cat /sys/class/misc/mali0/device/clock 2>/dev/null || echo -1)
        p4=$(cat /sys/devices/system/cpu/cpufreq/policy4/scaling_cur_freq 2>/dev/null || echo -1)
        p7=$(cat /sys/devices/system/cpu/cpufreq/policy7/scaling_cur_freq 2>/dev/null || echo -1)
        # MediaTek's DVFS tables report the clock the thermal policy really allows (scaling_cur_freq does not).
        bk=$(awk '{{print $1; exit}}' /proc/cpufreq/MT_CPU_DVFS_B/cpufreq_freq 2>/dev/null || echo -1)
        lk=$(awk '{{print $1; exit}}' /proc/cpufreq/MT_CPU_DVFS_L/cpufreq_freq 2>/dev/null || echo -1)
        cpu=-1; ap=-1; bat=-1
        for z in /sys/class/thermal/thermal_zone*; do
            t=$(cat "$z/type" 2>/dev/null)
            case "$t" in
                mtktscpu) cpu=$(cat "$z/temp" 2>/dev/null || echo -1) ;;
                mtktsAP)  ap=$(cat "$z/temp" 2>/dev/null || echo -1) ;;
                battery)  bat=$(cat "$z/temp" 2>/dev/null || echo -1) ;;
            esac
        done
        bcap=$(cat /sys/class/power_supply/battery/capacity 2>/dev/null || echo -1)
        rss=-1
        if [ -n "$pid" ] && [ -r "/proc/$pid/status" ]; then
            rss=$(awk '/^VmRSS:/{{print $2}}' "/proc/$pid/status" 2>/dev/null || echo -1)
        fi
        fg=$(dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -c '{PKG}/.*EmulationActivity')
        printf '%s %s %s %s %s %s %s %s %s %s %s %s %s\\n' "$pid" "$gpu" "$clk" "$p4" "$p7" "$cpu" "$ap" "$bat" "$bcap" "$rss" "$fg" "${{bk:--1}}" "${{lk:--1}}"
    """
    line = sh(cmd, timeout=5.0).strip().splitlines()
    if not line:
        return None
    parts = line[-1].split()
    if len(parts) < 11:
        return None

    def to_int(v, default=-1):
        try:
            return int(v)
        except ValueError:
            return default

    pid = to_int(parts[0], 0)
    return {
        "wall_ts": round(time.time(), 2),
        "pid": pid,
        "gpu_load_pct": to_int(parts[1]),
        "gpu_mhz": round(to_int(parts[2]) / 1000.0, 1) if to_int(parts[2]) > 0 else -1,
        "policy4_mhz": round(to_int(parts[3]) / 1000.0, 1) if to_int(parts[3]) > 0 else -1,
        "policy7_mhz": round(to_int(parts[4]) / 1000.0, 1) if to_int(parts[4]) > 0 else -1,
        "cpu_temp_c": round(to_int(parts[5]) / 1000.0, 1) if to_int(parts[5]) > 0 else -1,
        "ap_temp_c": round(to_int(parts[6]) / 1000.0, 1) if to_int(parts[6]) > 0 else -1,
        "batt_temp_c": round(to_int(parts[7]) / 1000.0, 1) if to_int(parts[7]) > 0 else -1,
        "batt_pct": to_int(parts[8]),
        "rss_mb": round(to_int(parts[9]) / 1024.0, 1) if to_int(parts[9]) > 0 else -1,
        "in_game": to_int(parts[10], 0) == 1,
        "b_mhz": round(to_int(parts[11]) / 1000.0, 1) if len(parts) > 11 and to_int(parts[11]) > 0 else -1,
        "l_mhz": round(to_int(parts[12]) / 1000.0, 1) if len(parts) > 12 and to_int(parts[12]) > 0 else -1,
    }


def percentile_nearest_rank(sorted_vals, q):
    if not sorted_vals:
        return None
    idx = min(len(sorted_vals) - 1, int(q * len(sorted_vals)))
    return sorted_vals[idx]


def percentile_linear(sorted_vals, q):
    if not sorted_vals:
        return None
    n = len(sorted_vals)
    pos = q * (n - 1)
    lo = int(pos)
    hi = min(n - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def compute_stats(dts):
    if not dts:
        return {}
    s = sorted(dts)
    span_s = sum(dts) / 1000.0
    p50 = percentile_nearest_rank(s, 0.50)
    p90 = percentile_nearest_rank(s, 0.90)
    p95 = percentile_nearest_rank(s, 0.95)
    p99 = percentile_nearest_rank(s, 0.99)
    p999 = percentile_nearest_rank(s, 0.999)
    v1 = sum(1 for x in dts if x < 25.0)
    v2 = sum(1 for x in dts if 25.0 <= x < 42.0)
    v3 = sum(1 for x in dts if 42.0 <= x < 58.0)
    v4 = sum(1 for x in dts if 58.0 <= x < 75.0)
    v5p = sum(1 for x in dts if x >= 75.0)
    n = len(dts)
    return {
        "frames": n,
        "span_s": round(span_s, 2),
        "fps_avg": round(n / span_s, 2) if span_s > 0 else 0.0,
        "ft_ms_p50": round(p50, 3),
        "ft_ms_p90": round(p90, 3),
        "ft_ms_p95": round(p95, 3),
        "ft_ms_p99": round(p99, 3),
        "ft_ms_p999": round(p999, 3),
        "ft_ms_max": round(s[-1], 3),
        "ft_ms_mean": round(sum(dts) / n, 3),
        "ft_ms_p50_lin": round(percentile_linear(s, 0.50), 3),
        "ft_ms_p90_lin": round(percentile_linear(s, 0.90), 3),
        "ft_ms_p95_lin": round(percentile_linear(s, 0.95), 3),
        "ft_ms_p99_lin": round(percentile_linear(s, 0.99), 3),
        "fps_p50": round(1000.0 / p50, 2) if p50 > 0 else 0.0,
        "fps_p90": round(1000.0 / p90, 2) if p90 > 0 else 0.0,
        "fps_p95": round(1000.0 / p95, 2) if p95 > 0 else 0.0,
        "fps_p99": round(1000.0 / p99, 2) if p99 > 0 else 0.0,
        "cadence": {
            "v1_lt25ms": v1,
            "v2_25_42ms": v2,
            "v3_42_58ms": v3,
            "v4_58_75ms": v4,
            "v5p_ge75ms": v5p,
            "ontime_le2v_pct": round(100.0 * (v1 + v2) / n, 3),
            "exact_2v_pct": round(100.0 * v2 / n, 3),
        },
    }


def summarize_telemetry(samples):
    if not samples:
        return {}

    def agg(key):
        vals = [x[key] for x in samples if x.get(key, -1) >= 0]
        if not vals:
            return None
        return {
            "min": round(min(vals), 1),
            "avg": round(sum(vals) / len(vals), 1),
            "max": round(max(vals), 1),
        }

    return {
        "samples": len(samples),
        "gpu_load_pct": agg("gpu_load_pct"),
        "gpu_mhz": agg("gpu_mhz"),
        "policy4_mhz": agg("policy4_mhz"),
        "policy7_mhz": agg("policy7_mhz"),
        "b_mhz": agg("b_mhz"),
        "l_mhz": agg("l_mhz"),
        "cpu_temp_c": agg("cpu_temp_c"),
        "ap_temp_c": agg("ap_temp_c"),
        "batt_temp_c": agg("batt_temp_c"),
        "batt_pct": agg("batt_pct"),
        "rss_mb": agg("rss_mb"),
        "in_game_pct": round(100.0 * sum(1 for x in samples if x.get("in_game")) / len(samples), 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=3600.0)
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    frames_csv = outdir / "frametimes.csv"
    telem_jsonl = outdir / "telemetry.jsonl"
    minutes_jsonl = outdir / "minutes.jsonl"
    gaps_jsonl = outdir / "gaps.jsonl"
    status_json = outdir / "status.json"
    summary_json = outdir / "summary.json"
    pid_file = outdir / "recorder.pid"
    pid_file.write_text(str(os.getpid()) + "\n")

    layer = find_layer()
    if not layer:
        print("ERROR: Eden SurfaceView layer not found", file=sys.stderr, flush=True)
        sys.exit(2)

    history = []
    for _ in range(10):
        history = poll_presents(layer)
        if history:
            break
        time.sleep(0.5)
    if not history:
        print("ERROR: empty initial SurfaceFlinger latency table", file=sys.stderr, flush=True)
        sys.exit(2)

    last_ts = history[-1]
    t0_mono = time.monotonic()
    t0_wall = time.time()
    t0_dev_ns = None
    last_flush_mono = t0_mono
    last_telem_mono = 0.0
    last_minute_idx = 0

    all_dts = []
    min_dts = []
    all_telem = []
    min_telem = []
    pending_csv = []
    gaps = []
    minute_records = []

    if not frames_csv.exists():
        frames_csv.write_text("ts_ns,dt_ms,elapsed_s\n")

    print(f"[recorder] started layer={layer} duration={args.duration:.0f}s t0={time.strftime('%H:%M:%S')}", flush=True)

    def flush_csv():
        if not pending_csv:
            return
        with frames_csv.open("a") as f:
            f.writelines(pending_csv)
        pending_csv.clear()

    def write_status(elapsed_s, done=False):
        cum = compute_stats(all_dts)
        latest_t = all_telem[-1] if all_telem else {}
        payload = {
            "running": not done,
            "done": done,
            "layer": layer,
            "started_wall": round(t0_wall, 2),
            "updated_wall": round(time.time(), 2),
            "elapsed_s": round(elapsed_s, 1),
            "remaining_s": round(max(0.0, args.duration - elapsed_s), 1),
            "target_s": args.duration,
            "gaps": len(gaps),
            "latest_telemetry": latest_t,
            "cumulative": cum,
            "minutes_completed": len(minute_records),
        }
        tmp = status_json.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2) + "\n")
        tmp.replace(status_json)

    while not STOP:
        now = time.monotonic()
        elapsed = now - t0_mono
        if elapsed >= args.duration:
            break

        # Telemetry every ~2.0 s
        if now - last_telem_mono >= 2.0:
            t = poll_telemetry()
            if t:
                t["elapsed_s"] = round(elapsed, 1)
                all_telem.append(t)
                min_telem.append(t)
                with telem_jsonl.open("a") as f:
                    f.write(json.dumps(t) + "\n")
            last_telem_mono = now

        batch = poll_presents(layer)
        if not batch:
            # Re-check layer name in case SurfaceView recreated
            new_layer = find_layer()
            if new_layer and new_layer != layer:
                gaps.append({"elapsed_s": round(elapsed, 2), "reason": "layer_changed", "old": layer, "new": new_layer})
                with gaps_jsonl.open("a") as f:
                    f.write(json.dumps(gaps[-1]) + "\n")
                layer = new_layer
                batch = poll_presents(layer)
                if batch:
                    last_ts = batch[-1]
            time.sleep(0.5)
            continue

        if last_ts not in batch:
            # Overlap lost (e.g. >4.2s pause or adb stall). Log gap and resync cleanly.
            gap_ms = round((batch[0] - last_ts) / 1e6, 2) if batch[0] > last_ts else -1.0
            rec = {
                "elapsed_s": round(elapsed, 2),
                "wall_ts": round(time.time(), 2),
                "reason": "overlap_lost",
                "gap_to_batch_start_ms": gap_ms,
                "batch_len": len(batch),
            }
            gaps.append(rec)
            with gaps_jsonl.open("a") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"[recorder] WARNING gap at t={elapsed:.1f}s (gap_to_batch_start={gap_ms}ms)", flush=True)
            # Still use valid intervals strictly inside the new batch
            prev = None
            for ts in batch:
                if ts <= last_ts:
                    continue
                if t0_dev_ns is None:
                    t0_dev_ns = ts
                if prev is not None:
                    dt = (ts - prev) / 1e6
                    all_dts.append(dt)
                    min_dts.append(dt)
                    pending_csv.append(f"{ts},{dt:.3f},{elapsed:.2f}\n")
                prev = ts
            if batch[-1] > last_ts:
                last_ts = batch[-1]
        else:
            for ts in batch:
                if ts <= last_ts:
                    continue
                if t0_dev_ns is None:
                    t0_dev_ns = last_ts
                dt = (ts - last_ts) / 1e6
                all_dts.append(dt)
                min_dts.append(dt)
                pending_csv.append(f"{ts},{dt:.3f},{elapsed:.2f}\n")
                last_ts = ts

        # Flush CSV every 10 s
        if now - last_flush_mono >= 10.0:
            flush_csv()
            write_status(elapsed, done=False)
            last_flush_mono = now

        # Per-minute rollup
        cur_min = int(elapsed // 60)
        if cur_min > last_minute_idx:
            mrec = {
                "minute": cur_min,
                "elapsed_s": round(elapsed, 1),
                "wall_time": time.strftime("%H:%M:%S"),
                "frame_stats": compute_stats(min_dts),
                "telemetry": summarize_telemetry(min_telem),
            }
            minute_records.append(mrec)
            with minutes_jsonl.open("a") as f:
                f.write(json.dumps(mrec) + "\n")
            fs = mrec["frame_stats"]
            tm = mrec["telemetry"]
            cpu_max = (tm.get("cpu_temp_c") or {}).get("max", -1)
            gpu_avg = (tm.get("gpu_load_pct") or {}).get("avg", -1)
            bat_pct = (tm.get("batt_pct") or {}).get("min", -1)
            print(
                f"[min {cur_min:02d}/60] fps={fs.get('fps_avg', 0):.2f} "
                f"p50={fs.get('ft_ms_p50', 0):.2f} p90={fs.get('ft_ms_p90', 0):.2f} "
                f"p95={fs.get('ft_ms_p95', 0):.2f} p99={fs.get('ft_ms_p99', 0):.2f} "
                f"max={fs.get('ft_ms_max', 0):.1f} gpu={gpu_avg}% cpuMax={cpu_max}C bat={bat_pct}%",
                flush=True,
            )
            min_dts.clear()
            min_telem.clear()
            last_minute_idx = cur_min
            write_status(elapsed, done=False)

        # Sleep remainder of ~0.72 s poll cadence
        loop_dt = time.monotonic() - now
        sleep_s = max(0.05, 0.72 - loop_dt)
        time.sleep(sleep_s)

    # Final partial minute if >= 10 s of frames remain
    elapsed_final = time.monotonic() - t0_mono
    if min_dts:
        mrec = {
            "minute": last_minute_idx + 1,
            "elapsed_s": round(elapsed_final, 1),
            "wall_time": time.strftime("%H:%M:%S"),
            "frame_stats": compute_stats(min_dts),
            "telemetry": summarize_telemetry(min_telem),
        }
        minute_records.append(mrec)
        with minutes_jsonl.open("a") as f:
            f.write(json.dumps(mrec) + "\n")

    flush_csv()
    write_status(elapsed_final, done=True)

    # Overall summary (both raw all-intervals and excluding >250ms loading/transition stalls)
    no_load_dts = [x for x in all_dts if x <= 250.0]
    summary = {
        "started_wall": round(t0_wall, 2),
        "ended_wall": round(time.time(), 2),
        "wall_elapsed_s": round(elapsed_final, 2),
        "target_s": args.duration,
        "layer": layer,
        "gaps_count": len(gaps),
        "gaps": gaps,
        "all_frames": compute_stats(all_dts),
        "active_gameplay_le250ms": compute_stats(no_load_dts),
        "loading_or_stalls_gt250ms": {
            "count": len(all_dts) - len(no_load_dts),
            "total_s": round(sum(x for x in all_dts if x > 250.0) / 1000.0, 2),
            "values_ms_top20": [round(x, 2) for x in sorted((x for x in all_dts if x > 250.0), reverse=True)[:20]],
        },
        "telemetry": summarize_telemetry(all_telem),
        "minutes": minute_records,
    }
    summary_json.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"[recorder] DONE elapsed={elapsed_final:.1f}s frames={len(all_dts)} summary={summary_json}", flush=True)
    af = summary["all_frames"]
    print(
        f"[recorder] OVERALL: fps={af.get('fps_avg')} p50={af.get('ft_ms_p50')} "
        f"p90={af.get('ft_ms_p90')} p95={af.get('ft_ms_p95')} p99={af.get('ft_ms_p99')} "
        f"max={af.get('ft_ms_max')}",
        flush=True,
    )


if __name__ == "__main__":
    main()
