#!/usr/bin/env python3
"""Count intervals containing a render area, once per size and attachment count.

An interval runs from one RendererVulkan::Composite start to the next.
Keep large areas (at least 960 by 530) and all areas with five or more
attachments. This identifies recurring targets without inferring the
content of any attachment or treating each pass as a new frame.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

EVENT = runpy.run_path(str(Path(__file__).with_name('presentation.py')))['EVENT']
COMPOSITE, BEGIN, AREA, PROFILER = 5, 21, 23, 25


def analyze(data):
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated trace')
    totals = Counter()
    intervals = 0
    thread = start = None
    pending = False
    targets = set()
    for ns, tid, kind, phase, arg, _ in EVENT.iter_unpack(data):
        if kind == PROFILER:
            raise ValueError('Use a trace without GPU timestamps')
        if kind not in (COMPOSITE, BEGIN, AREA):
            continue
        if thread is not None and thread != tid:
            raise ValueError('Multiple recording threads')
        thread = tid
        if kind == COMPOSITE and phase == 0:
            if start is not None:
                if ns <= start or pending:
                    raise ValueError('Invalid composite boundary')
                totals.update(targets)
                intervals += 1
            targets.clear()
            start = ns
        elif kind != COMPOSITE and start is not None:
            if phase != 2 or ns < start or pending != (kind == AREA):
                raise ValueError('Expected paired render pass and area markers')
            pending = kind == BEGIN
            if kind == AREA:
                width, height, count = arg & 0x3fff, (arg >> 14) & 0x3fff, arg >> 28
                if count >= 5 or (width >= 960 and height >= 530):
                    targets.add((width, height, count))
    if not intervals or not totals:
        raise ValueError('No qualifying areas in complete composite intervals')
    return dict(composite_intervals=intervals, areas=[
        dict(width=w, height=h, attachments=n, intervals=total)
        for (w, h, n), total in sorted(totals.items())])


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    print(json.dumps(analyze(cli.parse_args().trace.read_bytes()), indent=2))
