#!/usr/bin/env python3
"""Frame-time benchmark for Eden on an adb device.

Polls SurfaceFlinger's per-layer present timestamps (--latency keeps the last
~127 frames), merges them into one de-duplicated frame list, and reports
fps / frame-time percentiles plus CPU temperature over the run.

usage: bench.py <label> <seconds> [outdir]
Optional RP4_SF_CAPTURE names a new, private file for overlapping raw
timing dumps. Use tools/edentrace/display.py with a concurrent Eden trace.
"""
import json
import os
import subprocess
import sys
import time

label, secs = sys.argv[1], float(sys.argv[2])
outdir = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/results"
os.makedirs(outdir, exist_ok=True)
sf_path = os.environ.get('RP4_SF_CAPTURE')
sf_dumps = []


def sh(cmd):
    return subprocess.run(["adb", "shell", cmd], capture_output=True, text=True).stdout


def layer():
    # The layer list occasionally comes back without Eden's layer while the game is running
    # (seen twice on 2026-12-14), so look a few times before giving up.
    for attempt in range(4):
        for l in sh("dumpsys SurfaceFlinger --list").splitlines():
            if l.startswith("SurfaceView[" + os.environ.get("EDEN_PKG", "dev.eden.eden_emulator")) and "(BLAST)" in l:
                return l.strip()
        time.sleep(0.5)
    raise SystemExit("Eden SurfaceView layer not found")


def presents(name):
    out = sh(f"dumpsys SurfaceFlinger --latency '{name}'")
    if sf_path:
        sf_dumps.append(out)
    times = set()
    for line in out.splitlines()[1:]:
        p = line.split()
        if len(p) == 3 and p[1].isdigit():
            actual = int(p[1])
            if 0 < actual < 2**62:  # pending (INT64_MAX) / empty rows
                times.add(actual)
    return times


def sample(name, seconds):
    # The first dump is the previous scene (up to ~127 frames). Only count
    # frames presented after that dump, using the device clock for the window.
    history = presents(name)
    if not history:
        raise SystemExit("cannot establish the start of the SurfaceFlinger window")
    last = max(history)
    duration_ns = round(seconds * 1e9)
    frames, temps, gpu, clk = [], [], [], []
    deadline = time.monotonic() + seconds + 3
    while time.monotonic() < deadline:
        stats = sh("""
            cat /sys/module/ged/parameters/gpu_loading
            cat /sys/class/misc/mali0/device/clock
            for z in /sys/class/thermal/thermal_zone*; do
                read -r name < "$z/type"
                if [ "$name" = mtktscpu ]; then cat "$z/temp"; break; fi
            done
        """).splitlines()
        if len(stats) == 3:
            gpu.append(stats[0].strip())
            clk.append(stats[1].strip())
            temps.append(stats[2].strip())
        time.sleep(0.85)
        batch = presents(name)
        if not batch:
            continue
        if last not in batch:
            raise SystemExit("SurfaceFlinger history lost overlap, discarding incomplete capture")
        for stamp in sorted(batch):
            if stamp <= last:
                continue
            frames.append(stamp)
            last = stamp
            if stamp - frames[0] >= duration_ns:
                return frames, temps, gpu, clk
    raise SystemExit(f"did not capture {seconds:g} seconds of new frames")


if secs <= 0:
    raise SystemExit("duration must be positive")
f, temps, gpu, clk = sample(layer(), secs)
if sf_path:
    with open(sf_path, 'x') as raw:
        raw.write('\n'.join(sf_dumps))
# Count every interval, including genuine stalls. Missing samples fail above.
dts = [(b - a) / 1e6 for a, b in zip(f, f[1:])]
span = sum(dts) / 1000
s = sorted(dts)
pct = lambda q: s[min(len(s) - 1, int(q * len(s)))]
res = {
    "label": label, "seconds": round(span, 1), "frames": len(dts),
    "fps_avg": round(len(dts) / span, 2),
    "ft_ms_p50": round(pct(0.50), 2), "ft_ms_p90": round(pct(0.90), 2),
    "ft_ms_p99": round(pct(0.99), 2), "ft_ms_max": round(s[-1], 2),
    "fps_1pct_low": round(1000 / pct(0.99), 2),
    "gpu_load_pct_avg": round(sum(int(x) for x in gpu if x.isdigit()) / max(1, sum(1 for x in gpu if x.isdigit())), 1),
    "gpu_mhz_avg": round(sum(int(x) for x in clk if x.isdigit()) / max(1, sum(1 for x in clk if x.isdigit())) / 1000, 1),
    "gpu_mhz_min": round(min([int(x) for x in clk if x.isdigit()] or [0]) / 1000, 1),
    "cpu_temp_c": [round(int(x) / 1000, 1) for x in temps if x.isdigit()],
}
path = f"{outdir}/bench-{label}-{time.strftime('%H%M%S')}.json"
with open(path, "w") as output:
    json.dump({**res, "t0_ns": f[0], "frametimes_ms": [round(d, 3) for d in dts]}, output)
print(json.dumps(res))
print("saved", path)
