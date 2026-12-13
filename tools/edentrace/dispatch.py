#!/usr/bin/env python3
"""Summarize what ran on the CPU that eventually dispatched each Eden thread.

Use the output of ps -T -p <pid> -o TID,COMM plus an atrace -z sched file.
An occupant need not have caused a delay. A thread can migrate or wait for
a different CPU before dispatch. Durations on different threads may overlap.
The output contains only fixed thread roles, aggregate counts and timings.
"""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import io
import json
from pathlib import Path
import re
import zlib


GAME = ('CPUCore_0', 'CPUCore_1', 'CPUCore_2')
WAKE_BUCKETS = ('0-8', '9-16', '17-32', '33-50', '51+')
TRACK = (*GAME, 'GPU', 'VulkanWorker')
ROLES = (*TRACK, 'CPUCore_3', 'VulkanPresent', 'HostTiming', 'GPUFencingThrea', 'vi')
EVENT = re.compile(rb'-(\d+)\s+(?:\([^)]+\)\s+)?\[(\d+)\]\s+(\S+)\s+(\d+)\.(\d{6}): sched_(switch|waking): (.*)')
SWITCH = re.compile(rb'prev_pid=(\d+).*?prev_state=(\S+) ==> .*?next_pid=(\d+)')
WAKE = re.compile(rb' pid=(\d+) ')


def roles(snapshot):
    result = {0: 'idle'}
    for row in snapshot.splitlines():
        f = row.split()
        if len(f) > 1 and f[0].isdigit():
            name = f[1].strip('[]')
            if name == 'WorkerDraw':
                name = 'VulkanWorker'
            if name in TRACK and name in result.values():
                raise ValueError('Ambiguous Eden thread')
            result[int(f[0])] = name if name in ROLES else 'other_app_thread'
    return result


def events(lines, names):
    # All timestamps are in microseconds. A preempted task is runnable at once.
    running, off, ready = {}, {}, {}
    intervals, delays = defaultdict(list), defaultdict(list)
    for line in lines:
        if b'LOST EVENTS' in line:
            raise ValueError('Incomplete scheduler trace')
        if b'sched_switch:' not in line and b'sched_waking:' not in line:
            continue
        event = EVENT.search(line)
        if not event:
            raise ValueError('Unrecognized scheduler record')
        src, cpu, flags, seconds, us, kind, data = event.groups()
        t = int(seconds) * 1_000_000 + int(us)
        cpu = int(cpu)
        if kind == b'waking':
            tid = int(WAKE.search(data)[1])
            if names.get(tid) in TRACK:
                waker = names.get(int(src), 'system')
                if flags[2:3] in (b'h', b'H', b's'):
                    waker = 'irq'
                ready.setdefault(tid, (t, waker))
            continue
        prev, state, nxt = SWITCH.search(data).groups()
        prev, nxt = int(prev), int(nxt)
        if cpu in running:
            last, pid = running[cpu]
            if pid != prev or last > t:
                raise ValueError('Discontinuous CPU switch history')
            intervals[cpu].append((last, t, names.get(prev, 'system')))
        running[cpu] = t, nxt
        if names.get(prev) in TRACK:
            off[prev] = t, cpu
            if state.startswith(b'R'):
                ready[prev] = t, 'preempt'
        if nxt in ready:
            start, cause = ready.pop(nxt)
            if nxt in off:
                left, old_cpu = off[nxt]
                if left <= start <= t:
                    delays[names[nxt]].append((left, start, t, cpu, old_cpu, cause))
    return intervals, delays


def analyze(intervals, delays, windows=False):
    if not intervals or not delays:
        raise ValueError('No complete CPU scheduling data')
    result = {}
    for role, rows in sorted(delays.items()):
        activity, wakes, run, stats = Counter(), Counter(), Counter(), Counter()
        buckets = {key: dict(wakes=0, ready_us=0, migrations=0) for key in WAKE_BUCKETS}
        for core, spans in intervals.items():
            run[core] = sum(b - a for a, b, who in spans if who == role)
        for left, start, end, core, old, cause in rows:
            spans = intervals[core]
            if not spans or start < spans[0][0] or end > spans[-1][1]:
                continue
            duration = end - start
            stats['dispatches'] += 1
            stats['ready_us'] += duration
            if core != old:
                stats['migrated'] += 1
            if cause == 'preempt':
                stats['preemptions'] += 1
            else:
                wakes[cause] += 1
                if windows:
                    # Group by switch-out to wake request. Measure dispatch delay separately.
                    index = bisect_left((8, 16, 32, 50), start - left)
                    bucket = buckets[WAKE_BUCKETS[index]]
                    bucket['wakes'] += 1
                    bucket['ready_us'] += duration
                    bucket['migrations'] += int(core != old)
                if start - left <= 50:
                    stats['wakes_within_50us'] += 1
                    stats['ready_after_short_sleep_us'] += duration
            i = bisect_right(spans, start, key=lambda span: span[1])
            while i < len(spans) and spans[i][0] < end:
                a, b, who = spans[i]
                activity[who] += min(end, b) - max(start, a)
                i += 1
        if sum(activity.values()) != stats['ready_us']:
            raise ValueError('Incomplete accounting for dispatch delay')
        result[role] = dict(stats=stats, wake_sources=wakes,
                            eventual_cpu_while_ready_us=activity, running_by_cpu_us=run)
        if windows:
            result[role]['wake_windows_us'] = buckets
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('comm', type=Path)
    cli.add_argument('scheduler', type=Path)
    cli.add_argument('--windows', action='store_true',
                     help='Group wake counts, migrations and ready time by sleep duration')
    args = cli.parse_args()
    raw = args.scheduler.read_bytes().split(b'TRACE:', 1)[-1].lstrip(b'\r\n')
    data = events(io.BytesIO(zlib.decompress(raw)), roles(args.comm.read_text()))
    print(json.dumps(analyze(*data, windows=args.windows), indent=2, sort_keys=True))
