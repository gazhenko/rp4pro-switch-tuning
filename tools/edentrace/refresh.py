#!/usr/bin/env python3
"""Measure physical refresh and request timing in a scored RP4 walk.

Give the bench.py JSON followed by its overlapping private RP4_SF_CAPTURE
file. Do not supply a game that requests a future presentation time.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import runpy
from statistics import median

timestamps = runpy.run_path(str(Path(__file__).with_name('display.py')))['timestamps']


def measure(score, raw):
    rows = timestamps(raw)
    start = next((i for i, row in enumerate(rows) if row[0] == score['t0_ns']), None)
    values = score['frametimes_ms']
    if start is None or len(values) != score['frames'] or not values:
        raise ValueError('Missing start or invalid score')
    rows = rows[start:start + len(values) + 1]
    if len(rows) != len(values) + 1 or any(
        not request or request >= actual for actual, request in rows
    ):
        raise ValueError('Missing or ambiguous SurfaceFlinger timestamps')
    # Use 60 Hz only to count whole refreshes. Then divide measured elapsed
    # time by the number of refreshes to estimate the panel period.
    groups = defaultdict(list)
    ticks = 0
    for ms, (previous, _), (actual, request) in zip(values, rows, rows[1:]):
        delta = actual - previous
        count = round(delta * 60 / 1e9)
        if (count < 1 or abs(delta * 60 / 1e9 - count) > .1
                or round(delta / 1e6, 3) != ms):
            raise ValueError('Capture does not match this scored 60 Hz display window')
        ticks += count
        groups[count].append((actual - request) / 1e6)
    period = (rows[-1][0] - rows[0][0]) / ticks
    all_waits = [t for group in groups.values() for t in group]
    return dict(label=score['label'], refresh_ns=round(period, 2), refresh_count=ticks,
                drift_per_600_frames_ms=round(600 * (33_333_333 - 2 * period) / 1e6, 3),
                median_request_to_display_ms=round(median(all_waits), 3),
                by_refreshes={n: dict(intervals=len(waits), median_ms=round(median(waits), 3))
                              for n, waits in sorted(groups.items())})


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('score', type=Path)
    cli.add_argument('capture', type=Path)
    args = cli.parse_args()
    print(json.dumps(measure(json.loads(args.score.read_text()), args.capture.read_text()), indent=2))
