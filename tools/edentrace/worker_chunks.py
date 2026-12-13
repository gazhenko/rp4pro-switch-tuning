#!/usr/bin/env python3
"""Summarize np83 command chunk counters over complete guest intervals.

Each GPU submission publishes a group of counters for the chunks sent
to the Vulkan worker since the previous submission. The last value is
the largest number of chunks waiting in the queue before a handoff.
"""
import argparse
import json
from pathlib import Path
import runpy

EVENT = runpy.run_path(str(Path(__file__).with_name('presentation.py')))['EVENT']
QUEUE = 13
SENT, COMBINED, BUSY, PEAK = 104, 105, 106, 107


def analyze(data):
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated trace')
    stamps = []
    groups = []
    thread = start = None
    for ns, tid, kind, phase, arg, _ in EVENT.iter_unpack(data):
        if kind == QUEUE and phase == 2:
            stamps.append(ns)
        if kind not in (SENT, COMBINED, BUSY, PEAK):
            continue
        if phase != 2 or (thread is not None and tid != thread):
            raise ValueError('Wrong marker or producer thread')
        thread = tid
        if start is None:
            if kind != SENT:
                if groups:
                    raise ValueError('Missing first counter')
                continue
            start = ns
            counts = []
        if kind != SENT + len(counts) or ns < start:
            raise ValueError('Out-of-order counter group')
        counts.append(arg)
        if kind == PEAK:
            sent, combined, busy, peak = counts
            if sent == 0 or busy > sent or bool(busy) != bool(peak):
                raise ValueError('Inconsistent chunk totals')
            groups.append((start, ns, sent, combined, busy, peak))
            start = None
    if len(stamps) < 2 or stamps != sorted(set(stamps)):
        raise ValueError('Missing or unordered guest frames')
    totals = [(sent, combined, busy, peak) for begin, end, sent, combined, busy, peak in groups
              if stamps[0] <= begin and end < stamps[-1]]
    if not totals:
        raise ValueError('Missing complete counter groups')
    sent, combined, busy, peak = zip(*totals)
    return dict(guest_intervals=len(stamps)-1, groups=len(totals), sent=sum(sent),
                combined=sum(combined), sent_to_busy_queue=sum(busy), max_queued=max(peak),
                p95_queued=sorted(peak)[int(.95*len(peak))])


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    print(json.dumps(analyze(cli.parse_args().trace.read_bytes()), indent=2))
