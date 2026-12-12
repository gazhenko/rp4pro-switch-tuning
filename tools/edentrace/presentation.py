#!/usr/bin/env python3
"""Measure Eden RP4's presentation intervals before and after the queue call.

Run with the path of rp4-trace.bin. The span includes taking the submit mutex.
Android SurfaceFlinger timestamps remain the source for what reached the display.
"""

import statistics
import struct
import sys
from pathlib import Path


QUEUE_PRESENT = 9
EVENT = struct.Struct('<QIHHII')


def spans(data, event=QUEUE_PRESENT):
    """Match complete QueuePresent spans. Ignore a partial first or last frame."""
    start = None
    thread = None
    for ns, tid, kind, phase, _, _ in EVENT.iter_unpack(data):
        if kind != event:
            continue
        if thread is not None and tid != thread:
            raise ValueError('Multiple threads for the same queue event')
        thread = tid
        if phase == 0:
            if start is not None:
                raise ValueError('Missing end of queue span')
            start = ns
        elif phase == 1 and start is not None:
            if ns < start:
                raise ValueError('Negative queue event duration')
            yield start, ns
            start = None


def series(data):
    pairs = list(spans(data))
    if len(pairs) < 2:
        raise ValueError('Need at least two complete presentation calls')
    starts, ends = zip(*pairs)
    return {
        'Call duration': [(end - start) / 1e6 for start, end in pairs],
        'Between starts': [(b - a) / 1e6 for a, b in zip(starts, starts[1:])],
        'Between returns': [(b - a) / 1e6 for a, b in zip(ends, ends[1:])],
    }


def report(data):
    print('QueuePresent including submit mutex, in ms')
    print('Series               n    mean     min     p50     p90     p99     max')
    for name, values in series(data).items():
        ordered = sorted(values)
        n = len(values)
        stats = (statistics.mean(values), ordered[0], statistics.median(ordered),
                 ordered[int(n * .9)], ordered[int(n * .99)], ordered[-1])
        print(f'{name:16} {n:5}', *(f'{number:7.3f}' for number in stats))


if __name__ == '__main__':
    report(Path(sys.argv[1]).read_bytes())
