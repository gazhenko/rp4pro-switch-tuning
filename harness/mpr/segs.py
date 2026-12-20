#!/usr/bin/env python3
"""Per-marker 60 fps frame stats for a record_soak.py run.

Usage: segs.py RUN_DIR [--min-frames N]
Segments run from each events.jsonl marker to the next. Wall time maps to the
recorder's elapsed_s via status.json started_wall.
"""
import json
import math
import sys
from pathlib import Path


def pct(s, q):
    # nearest rank, same as record_soak.py
    if not s:
        return float("nan")
    k = max(0, min(len(s) - 1, math.ceil(q * len(s)) - 1))
    return s[k]


def stats(dts):
    if not dts:
        return None
    s = sorted(dts)
    span = sum(dts) / 1000.0
    n = len(dts)
    v1 = sum(1 for x in dts if x < 25.0)
    v2 = sum(1 for x in dts if 25.0 <= x < 42.0)
    v3p = n - v1 - v2
    return dict(n=n, span=span, fps=n / span if span else 0, p50=pct(s, .5), p90=pct(s, .9), p95=pct(s, .95),
                p99=pct(s, .99), mx=s[-1], on1=100.0 * v1 / n, v2=v2, v3p=v3p)


def load(run):
    run = Path(run)
    t0 = json.loads((run / "status.json").read_text())["started_wall"]
    frames = []
    with (run / "frametimes.csv").open() as f:
        next(f)
        for line in f:
            p = line.strip().split(",")
            if len(p) == 3:
                frames.append((float(p[2]), float(p[1])))
    ev = []
    ef = run / "events.jsonl"
    if ef.exists():
        for line in ef.read_text().splitlines():
            if line.strip():
                e = json.loads(line)
                ev.append((e["wall"] - t0, e["note"]))
    return frames, ev


def fmt(name, st):
    if not st:
        return f"{name[:46]:46s}  (no frames)"
    return (f"{name[:46]:46s} {st['span']:6.1f}s {st['fps']:6.2f} fps  p50 {st['p50']:6.2f}  p90 {st['p90']:6.2f}  "
            f"p95 {st['p95']:6.2f}  p99 {st['p99']:6.2f}  max {st['mx']:6.1f}  1v {st['on1']:5.1f}%  2v {st['v2']:4d}  3v+ {st['v3p']:3d}")


def main():
    run = sys.argv[1]
    minf = int(sys.argv[sys.argv.index("--min-frames") + 1]) if "--min-frames" in sys.argv else 30
    frames, ev = load(run)
    bounds = [(0.0, "start")] + ev + [(1e12, "end")]
    for (a, name), (b, _) in zip(bounds, bounds[1:]):
        d = [dt for (t, dt) in frames if a <= t < b]
        if len(d) >= minf:
            print(f"{a:7.1f} " + fmt(name, stats(d)))
    print("        " + fmt("ALL", stats([dt for _, dt in frames])))


if __name__ == "__main__":
    main()
