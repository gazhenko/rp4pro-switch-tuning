#!/usr/bin/env python3
"""Count square depth passes and periodic submits, using the np85 markers.

Use traces without GPU timestamps. Only consider complete intervals between
successive starts of RendererVulkan::Composite on the recording thread.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

EVENT = runpy.run_path(str(Path(__file__).with_name('presentation.py')))['EVENT']
COMPOSITE, BEGIN, END, AREA, CLEAR, PROFILER = 5, 21, 22, 23, 24, 25
ASPECT, POSTPONE, AFTER, LIMIT = 108, 109, 110, 111
DEPTH_FLAG = 1 << 30
DEPTH_ASPECT = 2


def analyze(data, cap):
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated trace')
    if cap and not 512 <= cap <= 1536:
        raise ValueError('Invalid depth cap')
    starts = []
    thread = None
    for i, (ns, tid, k, phase, _, _) in enumerate(EVENT.iter_unpack(data)):
        if k == PROFILER:
            raise ValueError('Use a trace without GPU timestamps')
        if k == COMPOSITE and phase == 0:
            if thread is not None and thread != tid:
                raise ValueError('Multiple composite threads')
            thread = tid
            if starts and ns <= starts[-1][0]:
                raise ValueError('Unordered composites')
            starts.append((ns, i))
    if len(starts) < 2:
        raise ValueError('No complete intervals')

    rows = memoryview(data)[starts[0][1]*EVENT.size:starts[-1][1]*EVENT.size]
    pending = active = expect = reopen = None
    depth = last_depth = closing = False
    areas = Counter()
    aspects = Counter()
    cuts = Counter()
    after = []
    passes = clears = postponed = matching = total_limits = 0
    for _, tid, k, phase, arg, _ in EVENT.iter_unpack(rows):
        if k not in (BEGIN, END, AREA, CLEAR, ASPECT, POSTPONE, AFTER, LIMIT):
            continue
        if tid != thread or phase != 2:
            raise ValueError('Invalid recording thread or marker')
        if (expect is not None and k != expect) or (k == ASPECT and expect != ASPECT):
            raise ValueError('Missing marker')
        expect = None
        if k == BEGIN:
            if active is not None:
                raise ValueError('Nested render passes')
            pending = arg
            expect = AREA
        elif k == AREA:
            if pending is None:
                raise ValueError('Area without a framebuffer')
            passes += 1
            active = (pending, arg)
            pending = None
            last_depth = False
            width, height, count = arg & 16383, (arg >> 14) & 16383, arg >> 28
            if count == 1 and width == height and width >= 512:
                expect = ASPECT
            else:
                reopen = None
        elif k == ASPECT:
            if active is None or width != height or width < 512 or count != 1:
                raise ValueError('Unexpected square target')
            depth = bool(arg & DEPTH_ASPECT)
            aspects[f'{width}x{height} mask {arg}'] += 1
            if depth:
                areas[width] += 1
                matching += int(active == reopen)
            reopen = None
        elif k == CLEAR and depth and arg & 8:
            clears += 1
        elif k == POSTPONE:
            if not depth or arg != 515 or arg >= cap:
                raise ValueError('Unexpected delayed submit')
            postponed += 1
        elif k == LIMIT:
            total_limits += 1
            if bool(arg & DEPTH_FLAG) != depth:
                raise ValueError('Inconsistent depth flag')
            if depth:
                counter = arg & ~DEPTH_FLAG
                if counter != (max(512, cap) // 4) * 4 + 3:
                    raise ValueError('Unexpected cut in depth pass')
                cuts[width] += 1
                closing = True
                expect = END
        elif k == END:
            reopen = active if closing else None
            active = None
            last_depth, depth, closing = depth, False, False
        elif k == AFTER:
            if not cap or active is not None or not last_depth or arg < 128:
                raise ValueError('Unexpected submit after depth pass')
            after.append(arg)
            last_depth = False
    if not total_limits or not areas or expect is not None:
        raise ValueError('Missing depth diagnostics')
    return dict(composite_intervals=len(starts)-1, depth_cap=cap, passes=passes,
                aspect_masks=dict(aspects), depth_passes=dict(areas), depth_clears=clears,
                periodic_submits=total_limits, cuts_in_depth=dict(cuts),
                matching_depth_reopens=matching, postponed=postponed,
                submits_after_depth=len(after), max_count_after_depth=max(after, default=0))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    cli.add_argument('cap', type=int)
    args = cli.parse_args()
    print(json.dumps(analyze(args.trace.read_bytes(), args.cap), indent=2, sort_keys=True))
