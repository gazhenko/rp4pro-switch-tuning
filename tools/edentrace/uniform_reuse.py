#!/usr/bin/env python3
"""Count exact graphics uniform reuses between frame ends in np90 and np91."""
import argparse
import json
from pathlib import Path
import runpy

EVENT = runpy.run_path(str(Path(__file__).with_name('presentation.py')))['EVENT']
COMPOSITE, START, MODE = 5, 130, 150
BOUNDS = [(0, 256), (257, 1024), (1025, 4096), (4097, 2**32 - 1)]
NAMES = ['0-256', '257-1024', '1025-4096', '4097+']
KEYS = ['requests', 'bytes', 'hits', 'bytes_reused', 'changed']


def check(bucket, row, mode):
    count, size, hits, saved, changed = row
    lo, hi = BOUNDS[bucket]
    enabled = mode & (1 if lo <= 4096 else 2)
    if hits + changed > count or (not enabled and (hits or changed)):
        raise ValueError('Inconsistent uniform counts')
    if not (max(1, lo) * hits <= saved <= hi * hits and
            lo * (count - hits) <= size - saved <= hi * (count - hits)):
        raise ValueError('Uniform sizes out of range')


def analyze(data):
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated trace')
    total = [[0] * len(KEYS) for _ in BOUNDS]
    thread = mode = begin = None
    blocks = 0
    values = []
    for ns, tid, kind, phase, arg, _ in EVENT.iter_unpack(data):
        if kind == COMPOSITE and phase == 0:
            if begin is not None:
                if ns <= begin or tid != thread or len(values) != 1 + MODE - START:
                    raise ValueError('Invalid frame boundary or incomplete counters')
                # Each bundle reports work since the preceding frame end. The
                # first one includes time before the first composite marker.
                if blocks:
                    for i in range(len(BOUNDS)):
                        start = 1 + i * len(KEYS)
                        row = values[start:start + len(KEYS)]
                        check(i, row, mode)
                        total[i] = [a + b for a, b in zip(total[i], row)]
                blocks += 1
            thread, begin, values = tid, ns, []
        if begin is None or kind < START or kind > MODE:
            continue
        expected = MODE if not values else START + len(values) - 1
        if tid != thread or phase != 2 or ns < begin or kind != expected:
            raise ValueError('Invalid uniform marker sequence')
        if kind == MODE:
            if values or arg not in (0, 1, 2, 3, 5, 7) or (mode is not None and arg != mode):
                raise ValueError('Unexpected uniform mode')
            mode = arg
        values.append(arg)
    if blocks < 2 or not any(row[0] for row in total):
        raise ValueError('No complete active samples')
    return dict(mode=mode, intervals=blocks - 1, totals=dict(zip(KEYS, map(sum, zip(*total)))),
                sizes={k: dict(zip(KEYS, row)) for k, row in zip(NAMES, total)})


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    print(json.dumps(analyze(cli.parse_args().trace.read_bytes()), indent=2))
