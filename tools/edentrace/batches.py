#!/usr/bin/env python3
"""Count np82 submissions and immediate framebuffer reopens on complete guest intervals."""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

EVENT = runpy.run_path(str(Path(__file__).with_name('presentation.py')))['EVENT']
QUEUE, BEGIN, END, AREA = 13, 21, 22, 23
OUTSIDE, EARLY, LIMIT, COMPUTE = 100, 101, 102, 103
ACTIVE = 1 << 30


def shape(area):
    return f'{area & 16383}x{(area >> 14) & 16383}x{area >> 28}'


def analyze(data, threshold):
    """Match each limit reached in a pass to its end and the very next begin.

    Eden reports the low 32 bits of the framebuffer handle and the size.
    An identical pair suggests reuse. Different handles can share the same low bits.
    """
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Malformed or saturated trace')
    rows = [(t, tid, k, arg) for t, tid, k, phase, arg, _ in EVENT.iter_unpack(data)
            if phase == 2 and k in (QUEUE, BEGIN, END, AREA, OUTSIDE, EARLY, LIMIT, COMPUTE)]
    stamps = [t for t, _, k, _ in rows if k == QUEUE]
    if len(stamps) < 2 or stamps != sorted(set(stamps)):
        raise ValueError('Missing or unordered guest frames')
    if threshold and not 64 <= threshold <= 512:
        raise ValueError('Invalid threshold')
    frames = len(stamps) - 1
    pending = active = closing = previous = expect = thread = None
    early = opportunities = cuts = hard = passes = 0
    reopened = Counter()
    limits = Counter()
    compute = Counter()
    for t, tid, k, arg in rows:
        if k == QUEUE or not stamps[0] <= t < stamps[-1]:
            continue
        if thread is not None and tid != thread:
            raise ValueError('Mixed recording threads')
        thread = tid
        if expect is not None and (k != EARLY or arg != expect):
            raise ValueError('Missing early submission')
        if pending is not None and k != AREA:
            raise ValueError('Missing render area')
        if closing and k != END:
            raise ValueError('Expected the limit to end the pass')
        if k == BEGIN:
            if active is not None:
                raise ValueError('Nested render passes')
            pending = arg
        elif k == AREA and pending is not None:
            passes += 1
            active = pending, arg
            if active == previous:
                reopened[shape(arg)] += 1
            pending = previous = None
        elif k == END:
            previous = active if closing else None
            active = closing = None
        elif k == OUTSIDE:
            if active is not None:
                raise ValueError('Boundary inside a pass')
            opportunities += 1
            if threshold and arg >= threshold:
                expect = arg
        elif k == EARLY:
            if expect is None:
                raise ValueError('Unexpected early submission')
            early += 1
            expect = None
        elif k == LIMIT:
            hard += 1
            limits[arg & ~ACTIVE] += 1
            if arg & ACTIVE:
                cuts += 1
                closing = True
            elif active is not None:
                raise ValueError('Inconsistent render pass state')
        elif k == COMPUTE and active is not None:
            # Storage descriptors, writable subset, image and texel descriptors.
            counts = tuple((arg >> shift) & 255 for shift in (0, 8, 16, 24))
            compute[f'{shape(active[1])} {counts}'] += 1
    if not hard or not opportunities:
        raise ValueError('Missing np82 diagnostics')
    return dict(guest_intervals=frames, threshold=threshold, boundaries=opportunities,
                passes=passes, early=early, at_limit=hard, limit_counts=dict(limits),
                limit_in_pass=cuts, matching_reopens=sum(reopened.values()),
                matching_by_shape=dict(reopened), compute_during_pass=dict(compute))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    cli.add_argument('threshold', type=int)
    args = cli.parse_args()
    print(json.dumps(analyze(args.trace.read_bytes(), args.threshold), indent=2, sort_keys=True))
