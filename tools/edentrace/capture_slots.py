#!/usr/bin/env python3
"""Measure reuse of applet capture resources in single-layer Kakariko traces.

For waits that entered the semaphore slow path we know the submission ID
of the previous use. Measure from the end of that previous slot wait to
the worker starting its Vulkan submission. The sample selects backed-up
frames. It cannot measure controller latency or typical frame latency.
"""
import argparse
import json
from pathlib import Path
import runpy
import statistics

EVENT = runpy.run_path(str(Path(__file__).with_name('presentation.py')))['EVENT']
SUBMIT, SEMAPHORE, LAYER, CAPTURE = 10, 11, 15, 18
BEGIN, END = 0, 1


def analyze(data):
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated trace')
    submissions = {}
    previous = {}
    waits = []
    matches = []
    thread = capture = count = expected = None
    slow = 0
    for ns, tid, kind, phase, arg, _ in EVENT.iter_unpack(data):
        if kind == SUBMIT and phase == BEGIN:
            if arg in submissions:
                raise ValueError('Duplicate submission number')
            submissions[arg] = ns
        if kind == CAPTURE:
            if thread is not None and tid != thread:
                raise ValueError('Mixed capture threads')
            thread = tid
            if phase == BEGIN:
                if capture is not None:
                    raise ValueError('Nested applet capture')
                capture = ns
                start = end = tick = None
            elif phase == END and capture is not None:
                if end is None or not capture <= start <= end <= ns:
                    raise ValueError('Incomplete capture')
                waits.append(end - start)
                if tick is not None:
                    slow += 1
                    if slot in previous:
                        matches.append((previous[slot], tick))
                previous[slot] = end
                capture = None
        elif capture is not None and tid == thread:
            if kind == LAYER and phase == BEGIN:
                slots, slot = divmod(arg, 1 << 16)
                if start is not None or not 0 <= slot < slots:
                    raise ValueError('Expected one valid applet layer')
                if count is not None and (slots != count or slot != expected):
                    raise ValueError('Capture slots did not rotate in order')
                count = slots
                expected = (slot + 1) % count
                start = ns
            elif kind == LAYER and phase == END:
                if start is None or end is not None:
                    raise ValueError('Mismatched layer wait')
                end = ns
            elif kind == SEMAPHORE and phase == BEGIN and start is not None and end is None:
                if tick is not None:
                    raise ValueError('Multiple semaphore waits on one slot')
                tick = arg

    if not waits:
        raise ValueError('No complete applet captures')
    delays = []
    for ready, tick in matches:
        if tick not in submissions or submissions[tick] < ready:
            raise ValueError('Missing or inconsistent worker submission')
        delays.append((submissions[tick] - ready) / 1e6)
    return dict(slots=count, captures=len(waits), total_wait_ms=round(sum(waits) / 1e6, 3),
                longest_wait_ms=round(max(waits) / 1e6, 3), over_5ms=sum(t > 5e6 for t in waits),
                semaphore_waits=slow, matched_prior_uses=len(delays),
                median_prior_ready_to_submit_ms=round(statistics.median(delays), 3) if delays else None)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    print(json.dumps(analyze(cli.parse_args().trace.read_bytes()), indent=2))
