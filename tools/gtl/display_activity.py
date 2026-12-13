"""Relate long Android display intervals to simultaneous game CPU and GPU activity.

Use bench.py JSON, the associated RP4_SF_CAPTURE and a GTL1 recording.
Intervals are on the display clock, so rendering for a late frame can
precede the interval. These statistics describe overlap, not causality.
"""
import argparse
from bisect import bisect_left
import json
from pathlib import Path
import runpy

TOOLS = Path(__file__).resolve().parents[1]
counters = runpy.run_path(str(TOOLS / 'edentrace/guest_gaps.py'))['counters']
timestamps = runpy.run_path(str(TOOLS / 'edentrace/display.py'))['timestamps']
load_samples = runpy.run_path(str(TOOLS / 'gtl/gtl.py'))['load_samples']
MS = 1_000_000


def report(bench, raw, threads, samples):
    displays = [t for t, _ in timestamps(raw)]
    start = bench['t0_ns']
    i = bisect_left(displays, start)
    stamps = displays[i:i + bench['frames'] + 1]
    if not stamps or stamps[0] != start or len(stamps) != bench['frames'] + 1:
        raise ValueError('Raw display capture does not cover the benchmark')
    intervals = [(b - a) / MS for a, b in zip(stamps, stamps[1:])]
    if not intervals or [round(dt, 3) for dt in intervals] != bench['frametimes_ms']:
        raise ValueError('Raw display intervals do not match the benchmark')
    mhz = bench['gpu_mhz_min']
    if not mhz or mhz <= 0 or mhz != bench['gpu_mhz_avg']:
        raise ValueError('Need matching minimum and mean GPU clock samples')
    ticks, _, measure = counters(threads, samples, mhz, set())
    end = stamps[-1]
    if ticks[0] > start or ticks[-1] < end:
        raise ValueError('Missing CPU or GPU samples at the window boundary')
    gaps = []
    for a, b in zip(stamps, stamps[1:]):
        if b - a <= 25 * MS:
            continue
        gaps.append(dict(start_ms=round((a - start) / MS, 3),
                         display_ms=round((b - a) / MS, 3), **measure(a, b)))
    return dict(frames=len(intervals), late=len(gaps),
                max_sample_step_ms=round(max(b - a for a, b in zip(ticks, ticks[1:])) / MS, 3),
                window=measure(start, end), gaps=gaps)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ['benchmark', 'display', 'activity']:
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(report(json.loads(args.benchmark.read_text()), args.display.read_text(),
                            *load_samples(args.activity)), indent=2))
