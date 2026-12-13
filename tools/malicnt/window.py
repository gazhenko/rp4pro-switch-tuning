#!/usr/bin/env python3
"""Summarize complete Mali counter samples inside an Eden trace.

Endpoints use the device monotonic clock. Counts cover all GPU clients.
Composition markers are a rate reference, not hardware frame boundaries.
"""
import argparse
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parent
decode = runpy.run_path(str(ROOT / 'decode.py'))
EVENT = runpy.run_path(str(ROOT.parent / 'edentrace/presentation.py'))['EVENT']


def window(recs, data):
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated Eden trace')
    marks = [ns for ns, _, event, phase, _, _ in EVENT.iter_unpack(data)
             if (event, phase) == (5, 0)]
    times = [ns for ns, _ in recs]
    for series in (marks, times):
        if len(series) < 2 or any(a >= b for a, b in zip(series, series[1:])):
            raise ValueError('Expected increasing timestamps')
    # A counter record covers the time since the previous dump. There
    # is no timestamp for the reset that precedes the first record.
    indices = [i for i in range(1, len(times))
               if marks[0] <= times[i-1] and times[i] <= marks[-1]]
    if not indices:
        raise ValueError('No complete overlapping counter samples')
    start = times[indices[0] - 1]
    stop = times[indices[-1]]
    count = sum(start < t <= stop for t in marks)
    if not count:
        raise ValueError('No compositions in counter window')
    totals = decode['summarize_samples']([recs[i] for i in indices])
    return dict(samples=len(indices), seconds=round((stop-start) / 1e9, 6),
                composition_starts=count, shader_cores=totals['_sc_cores'],
                device_totals={k: v for k, v in totals.items() if k.isupper()},
                per_composition={k: round(v / count, 2)
                                 for k, v in totals.items() if k.isupper()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('hardware', type=Path)
    parser.add_argument('eden', type=Path)
    args = parser.parse_args()
    print(json.dumps(window(decode['load'](args.hardware), args.eden.read_bytes()), indent=2))
