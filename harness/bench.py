#!/usr/bin/env python3
"""Frame-time benchmark for Eden on an adb device.

Polls SurfaceFlinger's per-layer present timestamps (--latency keeps the last
~127 frames), merges them into one de-duplicated frame list, and reports
fps / frame-time percentiles plus CPU temperature over the run.

usage: bench.py <label> <seconds> [outdir]
"""
import json, os, re, subprocess, sys, time

label, secs = sys.argv[1], float(sys.argv[2])
outdir = sys.argv[3] if len(sys.argv) > 3 else os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/results"
os.makedirs(outdir, exist_ok=True)

def sh(cmd):
    return subprocess.run(["adb", "shell", cmd], capture_output=True, text=True).stdout

def layer():
    for l in sh("dumpsys SurfaceFlinger --list").splitlines():
        if l.startswith("SurfaceView[" + os.environ.get("EDEN_PKG", "dev.eden.eden_emulator")) and "(BLAST)" in l:
            return l.strip()
    raise SystemExit("Eden SurfaceView layer not found")

L = layer()
frames = set()
temps = []
gpu = []
clk = []
t_end = time.time() + secs
while time.time() < t_end:
    out = sh(f"dumpsys SurfaceFlinger --latency '{L}'")
    for line in out.splitlines()[1:]:
        p = line.split()
        if len(p) == 3:
            actual = int(p[1])
            if 0 < actual < 2**62:  # skip pending (INT64_MAX) / empty rows
                frames.add(actual)
    t = sh("cat /sys/class/thermal/thermal_zone*/type /sys/class/thermal/thermal_zone*/temp 2>/dev/null")
    m = re.search(r"mtktscpu", t)
    gpu.append(sh("cat /sys/module/ged/parameters/gpu_loading").strip())
    clk.append(sh("cat /sys/class/misc/mali0/device/clock").strip())
    temps.append(sh("for z in /sys/class/thermal/thermal_zone*; do [ \"$(cat $z/type)\" = mtktscpu ] && cat $z/temp; done").strip())
    time.sleep(1.0)

f = sorted(frames)
# keep only frames inside the run window (latency buffer may include older frames)
dts = [(b - a) / 1e6 for a, b in zip(f, f[1:])]
dts = [d for d in dts if d < 1000]  # drop gaps from pauses
if not dts:
    raise SystemExit("no frames captured")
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
json.dump({**res, "t0_ns": f[0], "frametimes_ms": [round(d, 3) for d in dts]}, open(path, "w"))
print(json.dumps(res))
print("saved", path)
