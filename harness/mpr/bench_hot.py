#!/usr/bin/env python3
"""Tier 1 Pre-Heated Hot-Bench Recorder (SurfaceFlinger + MediaTek PPM/DVFS).

Records continuous SurfaceFlinger present timestamps for `duration` seconds
alongside 1-second hardware telemetry:
  - GPU load (%) and clock (MHz)
  - True MediaTek HW clocks: LL (0-3), L (4-6), B (7), CCI, DDR (kHz), Vcore (mV)
  - PPM thermal power (current_mw, limit_mw, thermal_active)
  - CPU isolated cores, mtktscpu, mtktsAP, battery temp/pct, Eden RSS (MiB)

Outputs a single self-contained JSON with exact p50/p90/p95/p99, % <= 2v,
and full telemetry stats for fast, low-variance A/B hill-climbing.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PKG = os.environ.get("EDEN_PKG", "dev.eden.eden_emulator.rp4")


def sh(cmd, timeout=5.0):
    try:
        r = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout)
        return r.stdout
    except Exception:
        return ""


def find_layer():
    for _ in range(6):
        for line in sh("dumpsys SurfaceFlinger --list").splitlines():
            if line.startswith(f"SurfaceView[{PKG}") and "(BLAST)" in line:
                return line.strip()
        time.sleep(0.5)
    raise SystemExit("Eden SurfaceView layer not found")


def poll_presents(layer):
    out = sh(f"dumpsys SurfaceFlinger --latency '{layer}'", timeout=4.0)
    ts = []
    for line in out.splitlines()[1:]:
        p = line.split()
        if len(p) == 3 and p[1].isdigit():
            a = int(p[1])
            if 0 < a < (1 << 62):
                ts.append(a)
    return sorted(set(ts))


def poll_hw():
    cmd = f"""
        pid=$(pidof {PKG} 2>/dev/null | awk '{{print $1}}'); pid=${{pid:-0}}
        gpu=$(cat /sys/module/ged/parameters/gpu_loading 2>/dev/null || echo -1)
        gclk=$(cat /sys/class/misc/mali0/device/clock 2>/dev/null || echo -1)
        ll=$(awk '{{print $1; exit}}' /proc/cpufreq/MT_CPU_DVFS_LL/cpufreq_freq 2>/dev/null || echo -1)
        l=$(awk '{{print $1; exit}}' /proc/cpufreq/MT_CPU_DVFS_L/cpufreq_freq 2>/dev/null || echo -1)
        b=$(awk '{{print $1; exit}}' /proc/cpufreq/MT_CPU_DVFS_B/cpufreq_freq 2>/dev/null || echo -1)
        cci=$(awk '{{print $1; exit}}' /proc/cpufreq/MT_CPU_DVFS_CCI/cpufreq_freq 2>/dev/null || echo -1)
        ddr=$(awk '/^DDR/{{print $3; exit}}' /sys/devices/platform/10012000.dvfsrc/helio-dvfsrc/dvfsrc_dump 2>/dev/null || echo -1)
        vcore=$(awk '/^Vcore/{{print $3; exit}}' /sys/devices/platform/10012000.dvfsrc/helio-dvfsrc/dvfsrc_dump 2>/dev/null || echo -1)
        curp=$(awk '/^current power/{{print $4; exit}}' /proc/ppm/policy/thermal_cur_power 2>/dev/null || echo -1)
        limp=$(awk '/^limited power/{{print $4; exit}}' /proc/ppm/policy/thermal_limit 2>/dev/null || echo -1)
        tact=$(awk '/PPM thermal activate/{{print $5; exit}}' /proc/ppm/policy/thermal_limit 2>/dev/null || echo -1)
        iso=$(cat /sys/devices/system/cpu/isolated 2>/dev/null | tr -d ' \\n'); iso=${{iso:-none}}
        cpu=-1; ap=-1
        for z in /sys/class/thermal/thermal_zone*; do
            t=$(cat "$z/type" 2>/dev/null)
            case "$t" in
                mtktscpu) cpu=$(cat "$z/temp" 2>/dev/null || echo -1) ;;
                mtktsAP)  ap=$(cat "$z/temp" 2>/dev/null || echo -1) ;;
            esac
        done
        rss=-1
        [ "$pid" != "0" ] && [ -r "/proc/$pid/status" ] && rss=$(awk '/^VmRSS:/{{print $2}}' "/proc/$pid/status" 2>/dev/null || echo -1)
        printf '%s %s %s %s %s %s %s %s %s %s %s %s %s %s %s %s\\n' "$pid" "$gpu" "$gclk" "$ll" "$l" "$b" "$cci" "$ddr" "$vcore" "$curp" "$limp" "$tact" "$iso" "$cpu" "$ap" "$rss"
    """
    lines = sh(cmd, timeout=5.0).strip().splitlines()
    if not lines:
        return None
    p = lines[-1].split()
    if len(p) < 16:
        return None

    def iv(x, d=-1):
        try:
            return int(x)
        except ValueError:
            return d

    return {
        "gpu_load_pct": iv(p[1]),
        "gpu_mhz": round(iv(p[2]) / 1000.0, 1) if iv(p[2]) > 0 else -1,
        "ll_mhz": round(iv(p[3]) / 1000.0, 1) if iv(p[3]) > 0 else -1,
        "l_mhz": round(iv(p[4]) / 1000.0, 1) if iv(p[4]) > 0 else -1,
        "b_mhz": round(iv(p[5]) / 1000.0, 1) if iv(p[5]) > 0 else -1,
        "cci_mhz": round(iv(p[6]) / 1000.0, 1) if iv(p[6]) > 0 else -1,
        "ddr_mhz": round(iv(p[7]) / 1000.0, 1) if iv(p[7]) > 0 else -1,
        "vcore_mv": round(iv(p[8]) / 1000.0, 1) if iv(p[8]) > 0 else -1,
        "ppm_cur_mw": iv(p[9]),
        "ppm_lim_mw": iv(p[10]),
        "ppm_th_active": iv(p[11]),
        "isolated": p[12],
        "cpu_temp_c": round(iv(p[13]) / 1000.0, 1) if iv(p[13]) > 0 else -1,
        "ap_temp_c": round(iv(p[14]) / 1000.0, 1) if iv(p[14]) > 0 else -1,
        "rss_mb": round(iv(p[15]) / 1024.0, 1) if iv(p[15]) > 0 else -1,
    }


def pct(s, q):
    # nearest rank (matches record_soak.py / segs.py)
    import math
    return s[max(0, min(len(s) - 1, math.ceil(q * len(s)) - 1))]


def agg(samples, k):
    vals = [x[k] for x in samples if isinstance(x.get(k), (int, float)) and x[k] >= 0]
    if not vals:
        return None
    return {"min": round(min(vals), 1), "avg": round(sum(vals) / len(vals), 1), "max": round(max(vals), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("label")
    ap.add_argument("duration", type=float)
    ap.add_argument("outdir")
    args = ap.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    layer = find_layer()
    hist = poll_presents(layer)
    if not hist:
        raise SystemExit("empty initial SF history")
    last_ts = hist[-1]
    t0 = time.monotonic()
    last_hw = 0.0
    dts = []
    hw = []
    gaps = 0
    t_first_dev = None

    while True:
        now = time.monotonic()
        el = now - t0
        if el >= args.duration:
            break
        if now - last_hw >= 1.0:
            s = poll_hw()
            if s:
                s["t"] = round(el, 1)
                hw.append(s)
            last_hw = now
        batch = poll_presents(layer)
        if not batch:
            time.sleep(0.25)
            continue
        if last_ts not in batch:
            gaps += 1
            prev = None
            for ts in batch:
                if ts <= last_ts:
                    continue
                if prev is not None:
                    dts.append((ts - prev) / 1e6)
                prev = ts
            if batch[-1] > last_ts:
                last_ts = batch[-1]
        else:
            for ts in batch:
                if ts <= last_ts:
                    continue
                if t_first_dev is None:
                    t_first_dev = last_ts
                dts.append((ts - last_ts) / 1e6)
                last_ts = ts
        dt_loop = time.monotonic() - now
        time.sleep(max(0.05, 0.72 - dt_loop))

    s = sorted(dts)
    span = sum(dts) / 1000.0
    n = len(dts)
    v1 = sum(1 for x in dts if x < 25.0)
    v2 = sum(1 for x in dts if 25.0 <= x < 42.0)
    v3 = sum(1 for x in dts if 42.0 <= x < 58.0)
    v4 = sum(1 for x in dts if 58.0 <= x < 75.0)
    v5p = sum(1 for x in dts if x >= 75.0)
    iso_counts = {}
    for x in hw:
        k = x.get("isolated", "none")
        iso_counts[k] = iso_counts.get(k, 0) + 1
    th_active_pct = round(100.0 * sum(1 for x in hw if x.get("ppm_th_active") == 1) / max(1, len(hw)), 1)
    lim_nonzero = [x["ppm_lim_mw"] for x in hw if x.get("ppm_lim_mw", 0) > 0]

    summary = {
        "label": args.label,
        "seconds": round(span, 2),
        "frames": n,
        "gaps": gaps,
        "fps_avg": round(n / span, 2) if span > 0 else 0.0,
        "ft_ms_p50": round(pct(s, 0.50), 2),
        "ft_ms_p90": round(pct(s, 0.90), 2),
        "ft_ms_p95": round(pct(s, 0.95), 2),
        "ft_ms_p99": round(pct(s, 0.99), 2),
        "ft_ms_max": round(s[-1], 2),
        "ontime_le1v_pct": round(100.0 * v1 / n, 2),
        "ontime_le2v_pct": round(100.0 * (v1 + v2) / n, 2),
        "cadence": {"v1": v1, "v2": v2, "v3": v3, "v4": v4, "v5p": v5p},
        "hw": {
            "gpu_load_pct": agg(hw, "gpu_load_pct"),
            "gpu_mhz": agg(hw, "gpu_mhz"),
            "ll_mhz": agg(hw, "ll_mhz"),
            "l_mhz": agg(hw, "l_mhz"),
            "b_mhz": agg(hw, "b_mhz"),
            "cci_mhz": agg(hw, "cci_mhz"),
            "ddr_mhz": agg(hw, "ddr_mhz"),
            "vcore_mv": agg(hw, "vcore_mv"),
            "ppm_cur_mw": agg(hw, "ppm_cur_mw"),
            "ppm_lim_mw_when_active": {
                "min": min(lim_nonzero),
                "avg": round(sum(lim_nonzero) / len(lim_nonzero), 1),
                "max": max(lim_nonzero),
            } if lim_nonzero else None,
            "ppm_thermal_active_pct": th_active_pct,
            "isolated_counts": iso_counts,
            "cpu_temp_c": agg(hw, "cpu_temp_c"),
            "ap_temp_c": agg(hw, "ap_temp_c"),
            "rss_mb": agg(hw, "rss_mb"),
        },
    }
    out = outdir / f"hot-{args.label}-{time.strftime('%H%M%S')}.json"
    out.write_text(json.dumps({**summary, "frametimes_ms": [round(x, 3) for x in dts], "hw_samples": hw}, indent=2) + "\n")
    print(json.dumps(summary))
    print("saved", out)


if __name__ == "__main__":
    main()
