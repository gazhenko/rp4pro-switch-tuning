#!/usr/bin/env python3
"""Group non-MSAA image downloads recorded by np86, omitting addresses.

An event describes the first region of each call and the size of its
destination range, which can include pitch padding. Count calls once
irrespective of the number of destinations or regions.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

EVENT = runpy.run_path(str(Path(__file__).with_name('presentation.py')))['EVENT']
COMPOSITE, BEGIN, END, AREA = 5, 21, 22, 23
IMAGE, REGION, BYTES, FLAGS, FORMAT, CALLER = range(112, 118)


def rect(arg):
    return f'{arg & 65535}x{arg >> 16}'


def analyze(data):
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated trace')
    starts = [(t, tid, i) for i, (t, tid, k, p, _, _) in enumerate(EVENT.iter_unpack(data))
              if k == COMPOSITE and p == 0]
    if len(starts) < 2 or any(t[0] >= u[0] or t[1] != u[1] for t, u in zip(starts, starts[1:])):
        raise ValueError('Need ordered composites from one recording thread')
    records = memoryview(data)[starts[0][2]*EVENT.size:starts[-1][2]*EVENT.size]
    thread = starts[0][1]
    counts = Counter()
    pending = False
    active = None
    fields = []
    for ns, tid, k, phase, arg, _ in EVENT.iter_unpack(records):
        if k not in (BEGIN, END, AREA) and not IMAGE <= k <= CALLER:
            continue
        if thread != tid or phase != 2:
            raise ValueError('Unexpected thread or phase')
        if (k == AREA) != pending or (fields and k != IMAGE + len(fields)):
            raise ValueError('Missing marker')
        if k == BEGIN:
            if active:
                raise ValueError('Nested passes')
            pending = True
        elif k == AREA:
            active = f'{arg & 16383}x{(arg >> 14) & 16383}x{arg >> 28}'
            pending = False
        elif k == END:
            active = None
        else:
            if k != IMAGE + len(fields):
                raise ValueError('Unexpected download marker')
            fields.append(arg)
            if k == CALLER:
                image, copy, size, flags, fmt, _ = fields
                fields = []
                inside = bool(flags & (1 << 16))
                same = bool(flags & (1 << 17))
                targets, regions = (flags >> 8) & 255, flags & 255
                if not targets or not regions or inside != bool(active) or (same and not inside):
                    raise ValueError('Invalid transfer or attachment state')
                counts[rect(image), rect(copy), fmt, size, targets, regions, flags >> 20,
                       active, same] += 1
    if pending or fields or not counts:
        raise ValueError('Incomplete or missing downloads')
    return dict(composite_intervals=len(starts)-1, calls=sum(counts.values()), groups=[
        dict(image=image, first_extent=copy, format_id=fmt, first_buffer_bytes=size,
             destinations=targets, regions=regions, aspect_mask=mask, active_area=active,
             source_is_attachment=same, calls=count)
        for (image, copy, fmt, size, targets, regions, mask, active, same), count
        in counts.most_common()])


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    print(json.dumps(analyze(cli.parse_args().trace.read_bytes()), indent=2))
