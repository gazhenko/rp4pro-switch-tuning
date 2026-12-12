#!/usr/bin/env python3
"""Pool RP4 SurfaceFlinger intervals from bench.py captures of one scenario."""
import argparse
import json
import math
from pathlib import Path
import statistics


def summarize(intervals, target, refresh_ms=16.661):
    if not intervals or any(t <= 0 or not math.isfinite(t) for t in intervals):
        raise ValueError('Expected positive frame intervals')
    if target not in (30, 60) or not math.isfinite(refresh_ms) or refresh_ms <= 0:
        raise ValueError('Expected a 30 or 60 fps target and a positive refresh interval')
    # On the RP4 display a 30 fps game holds each frame for two refreshes.
    periods = 60 // target
    counts = [math.floor(t / refresh_ms + 0.5) for t in intervals]
    n = len(counts)
    return {
        'frames': n,
        'fps_avg': round(1000 * n / sum(intervals), 2),
        'target_periods': periods,
        'at_target_interval_pct': round(100 * counts.count(periods) / n, 2),
        'short': sum(c < periods for c in counts),
        'long': sum(c > periods for c in counts),
        # A single stall may occupy many display refreshes. Count the
        # excess separately so early frames cannot hide late ones at 30 fps.
        'one_refresh_late': counts.count(periods + 1),
        'extra_refreshes': sum(c - periods for c in counts if c > periods),
        'extra_refreshes_over_100ms': sum(
            c - periods for c, ms in zip(counts, intervals) if ms > 100 and c > periods
        ),
        'at_least_double': sum(c >= 2 * periods for c in counts),
        'mean_abs_error_ms': round(statistics.mean(abs(t - periods * refresh_ms) for t in intervals), 3),
        'p99_ms': round(sorted(intervals)[int(n * .99)], 2),
        'max_ms': round(max(intervals), 2),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', type=int, choices=(30, 60))
    parser.add_argument('files', nargs='+', type=Path)
    args = parser.parse_args()
    if len(set(p.resolve() for p in args.files)) != len(args.files):
        parser.error('A capture was supplied more than once')
    intervals = []
    for p in args.files:
        row = json.loads(p.read_text())
        times = row['frametimes_ms']
        if len(times) != row['frames'] or not times:
            parser.error(f'Incomplete capture in {p}')
        intervals.extend(times)
    print(json.dumps(summarize(intervals, args.target), indent=2))
