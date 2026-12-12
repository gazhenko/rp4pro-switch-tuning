#!/usr/bin/env python3
"""Match Eden queue calls to an overlapping SurfaceFlinger --latency capture.

Run bench.py with RP4_SF_CAPTURE set to a new file and enable the Eden
trace during the same gameplay window. Pass rp4-trace.bin and the text
capture to this script. Keep raw data private. The first timestamp on
this device falls inside the application's queue call. A requested
presentation time in the future breaks this assumption, so reject
insufficient coverage instead of estimating the frame offset.
"""
from bisect import bisect_right
from collections import defaultdict
import argparse
import json
from pathlib import Path
import runpy
import statistics

presentation = runpy.run_path(str(Path(__file__).with_name('presentation.py')))


def timestamps(raw):
    rows = {}
    for line in raw.splitlines():
        fields = line.split()
        if len(fields) != 3 or not all(f.isdigit() for f in fields):
            continue
        request, actual, _ = map(int, fields)
        if not 0 < actual < 2**62:
            continue
        if rows.setdefault(actual, request) != request:
            # More than one buffer can share a display timestamp. Keep
            # a gap here, avoiding a false interval across the ambiguity.
            rows[actual] = None
    return sorted(rows.items())


def compare(calls, raw, refresh_ns=16_661_000):
    if not calls or refresh_ns <= 0:
        raise ValueError('Need presentation calls and a positive display period')
    starts, ends = zip(*calls)
    if any(start > end or (i and start <= ends[i - 1])
           for i, (start, end) in enumerate(calls)):
        raise ValueError('Invalid or overlapping queue calls')
    groups = defaultdict(list)
    previous = None
    matched = 0
    last_index = -1
    for display, requested in timestamps(raw):
        if requested is None:
            previous = None
            continue
        i = bisect_right(starts, requested) - 1
        if i < 0 or requested > ends[i]:
            previous = None
            continue
        if i <= last_index or display < requested:
            raise ValueError('Ambiguous or nonmonotonic presentation mapping')
        matched += 1
        if previous is not None and i == last_index + 1:
            periods = int((display - previous) / refresh_ns + 0.5)
            key = '3+' if periods >= 3 else str(periods)
            groups[key].append((display - previous, starts[i] - starts[i-1],
                                ends[i] - starts[i], display - starts[i]))
        last_index, previous = i, display
    if matched < 0.95 * len(calls) or not groups:
        raise ValueError('Cannot reliably match the clocks and queue requests')
    series = {}
    for key, rows in sorted(groups.items()):
        series[key] = dict(intervals=len(rows))
        for name, values in zip(('display_ms', 'between_calls_ms', 'call_ms',
                                 'start_to_display_ms'), zip(*rows)):
            series[key][name] = round(statistics.mean(values) / 1e6, 3)
    return dict(calls=len(calls), matched=matched, refresh_ns=refresh_ns,
                adjacent_intervals=sum(map(len, groups.values())), by_refreshes=series)


def halves(data, raw):
    """Compare rates on the same clock without pairing guest and host buffers."""
    records = presentation['EVENT'].iter_unpack(data)
    queued = []
    first, last = None, None
    for stamp, _, kind, phase, _, _ in records:
        first = stamp if first is None else min(first, stamp)
        last = stamp if last is None else max(last, stamp)
        if kind == 13 and phase == 2:
            queued.append(stamp)
    shown = [actual for actual, _ in timestamps(raw)]
    if not queued or not shown or first == last or shown[0] > first or shown[-1] < last:
        raise ValueError('Expected display samples covering an entire guest trace')
    mid = (first + last) // 2
    rows = []
    for start, stop in ((first, mid), (mid, last)):
        seconds = (stop - start) / 1e9
        row = dict(seconds=round(seconds, 4))
        for name, stamps in (('guest', queued), ('display', shown)):
            count = sum(start <= t < stop for t in stamps)
            row[name + '_frames'] = count
            row[name + '_fps'] = round(count / seconds, 2)
        rows.append(row)
    return rows


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    cli.add_argument('latency', type=Path)
    args = cli.parse_args()
    data = args.trace.read_bytes()
    raw = args.latency.read_text()
    result = compare(list(presentation['spans'](data)), raw)
    result['trace_halves'] = halves(data, raw)
    print(json.dumps(result, indent=2))
