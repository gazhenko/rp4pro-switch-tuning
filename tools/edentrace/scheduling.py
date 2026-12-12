#!/usr/bin/env python3
"""Compare Eden guest frame boundaries with an overlapping Android scheduler trace.

Run ps -T -p <Eden PID> -o TID,COMM and adb exec-out atrace -z -t 5 -b 32768 sched
during a longer Eden RP4 trace. Keep ps and atrace files private. Example invocation

    python3 -I scheduling.py rp4-trace.bin threads.txt sched.z

Times use both traces' device clock. Ready time starts at sched_waking or preemption
and ends at dispatch. This includes wakeup overhead. Only complete slices count.
"""
import bisect
import io
import re
import statistics
import struct
import sys
import zlib
from collections import defaultdict
from pathlib import Path


THREADS = ('CPUCore_0', 'CPUCore_1', 'CPUCore_2', 'GPU', 'VulkanWorker')
EVENT = re.compile(rb'-(\d+)\s+[^\n]*?\s(\d+)\.(\d{6}): sched_(waking|switch): (.*)')
SWITCH = re.compile(rb'prev_pid=(\d+) .*?prev_state=(\S+) ==> .*?next_pid=(\d+)')
WAKING = re.compile(rb' pid=(\d+) ')


def schedule(lines, names, dispatches=None):
    """Optionally record (ready, start, cause) for each observed dispatch."""
    ready, active, spans = {}, {}, defaultdict(list)
    kicks = 0
    for line in lines:
        if b'LOST EVENTS' in line:
            raise ValueError('Incomplete scheduler trace')
        if b'sched_waking:' not in line and b'sched_switch:' not in line:
            continue
        if not any(key in line for key in (b'CPUCore_', b'VulkanWorker', b'WorkerDraw', b'GPU ')):
            continue
        event = EVENT.search(line)
        if not event:
            continue
        src, sec, usec, kind, data = event.groups()
        stamp = int(sec) * 1000000 + int(usec)
        if kind == b'waking':
            dst = int(WAKING.search(data)[1])
            if dst in names:
                ready.setdefault(dst, (stamp, 'wake'))
                if names.get(int(src)) == 'GPU' and names[dst] == 'VulkanWorker':
                    kicks += 1
            continue
        prev, state, nxt = SWITCH.search(data).groups()
        prev, nxt = int(prev), int(nxt)
        if prev in active:
            wake, start = active.pop(prev)
            spans[names[prev]].append((wake, start, stamp))
        if prev in names and state.startswith(b'R'):
            ready[prev] = (stamp, 'preempt')
        if nxt in names:
            wake, cause = ready.pop(nxt, (stamp, None))
            active[nxt] = (wake, stamp)
            if dispatches is not None and cause is not None:
                dispatches[names[nxt]].append((wake, stamp, cause))
    if not spans:
        raise ValueError('No matching Eden threads in scheduler trace')
    return spans, kicks


def dispatch_totals(rows, first, last):
    """Count whole delays, excluding waits cut by either end of the sample."""
    totals = {'wake': [0, 0], 'preempt': [0, 0], 'long': [0, 0]}
    for ready, start, cause in rows:
        if not first <= ready <= start <= last:
            continue
        delay = start - ready
        totals[cause][0] += 1
        totals[cause][1] += delay
        if delay >= 500:
            totals['long'][0] += 1
            totals['long'][1] += delay
    return totals


def frame_times(slices, frames):
    """Clip running and runnable durations to each complete guest interval."""
    ends = [end for _, _, end in slices]
    for a, b in zip(frames, frames[1:]):
        running = delayed = 0
        for wake, start, end in slices[bisect.bisect_right(ends, a):bisect.bisect_left(ends, b)+1]:
            running += max(0, min(b, end) - max(a, start))
            delayed += max(0, min(b, start) - max(a, wake))
        yield (b - a, running, delayed)


def report(eden, ps, atrace):
    names = {}
    for row in Path(ps).read_text().splitlines():
        fields = row.split()
        if len(fields) > 1 and fields[0].isdigit():
            name = fields[1].strip('[]')
            if name in THREADS or name == 'WorkerDraw':
                names[int(fields[0])] = 'VulkanWorker' if name == 'WorkerDraw' else name
    if len(names) != len(set(names.values())):
        raise ValueError('Ambiguous names in process snapshot')
    payload = Path(atrace).read_bytes().split(b'TRACE:', 1)[-1].lstrip(b'\r\n')
    dispatches = defaultdict(list)
    spans, kicks = schedule(io.BytesIO(zlib.decompress(payload)), names, dispatches)
    first = min(s[0][0] for s in spans.values())
    last = max(s[-1][2] for s in spans.values())
    frames = sorted(t // 1000 for t, _, event, phase, _, _ in
                    struct.iter_unpack('<QIHHII', Path(eden).read_bytes())
                    if event == 13 and phase > 1 and first <= t // 1000 <= last)
    if len(frames) < 2:
        raise ValueError('No complete guest frame in scheduler trace')
    print(f'{(last-first)/1e6:.3f} s, {len(frames)-1} guest intervals, {kicks} GPU to VulkanWorker wakeups')
    print('Mean times in ms by guest interval (fast <=16.667, slow >20)')
    print('Thread          group       n    frame  running    ready')
    for thread in THREADS:
        if thread not in spans:
            continue
        groups = defaultdict(list)
        for row in frame_times(spans[thread], frames):
            groups['fast' if row[0] <= 16667 else 'slow' if row[0] > 20000 else 'middle'].append(row)
        for group in ('fast', 'middle', 'slow'):
            rows = groups[group]
            if rows:
                means = [statistics.mean(col) / 1000 for col in zip(*rows)]
                print(f'{thread:15} {group:7} {len(rows):5}', *(f'{v:8.3f}' for v in means))
    print('\nReady to run, whole waits within guest frame range. Last pair is a subset of both causes.')
    print('Thread             wakes   wait ms  preempt   wait ms  >=0.5ms   wait ms')
    for thread in THREADS:
        if thread in dispatches:
            totals = dispatch_totals(dispatches[thread], frames[0], frames[-1])
            print(f'{thread:15}', *(f'{n:7} {us/1000:9.3f}' for n, us in totals.values()))


if __name__ == '__main__':
    report(*sys.argv[1:])
