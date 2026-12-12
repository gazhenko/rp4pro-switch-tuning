#!/usr/bin/env python3
"""Summarize the guest mutex counters in an Eden RP4 np54 trace.

Use the first and last QueueBuffer events to count whole guest intervals.
An observed release can serve multiple callers, and an emulated thread can
resume on a different host thread. Never pair spans by host TID or report a
release gap as the wait duration of an individual thread.
"""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path
import struct

RECORD = struct.Struct('<QIHHII')
QUEUE, REQUEST, QUEUED, RELEASED, HANDOFF, NOTICED = 13, 29, 30, 31, 32, 33


def summarize(data):
    if len(data) % RECORD.size or len(data) >= (1 << 20) * RECORD.size:
        raise ValueError('Truncated or saturated Eden trace')
    frames, requests = [], []
    releases = defaultdict(list)
    counters = Counter()
    for t, _, event, phase, _, _ in RECORD.iter_unpack(data):
        if event == QUEUE and phase >= 2:
            frames.append(t)
    frames.sort()
    n = len(frames) - 1
    if n < 1 or frames[0] == frames[-1]:
        raise ValueError('No complete guest frame intervals')
    for t, _, event, phase, addr, _ in RECORD.iter_unpack(data):
        if not frames[0] <= t < frames[-1]:
            continue
        if event == REQUEST and phase == 0:
            requests.append((t, addr))
        if event == RELEASED and phase >= 2:
            releases[addr].append(t)
        if phase >= 2:
            counters[event] += 1
    if not requests:
        raise ValueError('No mutex requests in this trace')
    for times in releases.values():
        times.sort()
    gaps = []
    for t, addr in requests:
        times = releases[addr]
        k = bisect_left(times, t)
        if k < len(times):
            gaps.append(times[k] - t)
    addresses = Counter(addr for _, addr in requests)
    return {
        'intervals': n,
        'seconds': round((frames[-1] - frames[0]) * 1e-9, 3),
        'guest_fps': round(n * 1e9 / (frames[-1] - frames[0]), 2),
        'requests': len(requests),
        'addresses': len(addresses),
        'busiest_address_pct': round(100 * max(addresses.values()) / len(requests), 1),
        'queued': counters[QUEUED],
        'releases': counters[RELEASED],
        'handoffs': counters[HANDOFF],
        'observed_during_delay': counters[NOTICED],
        'requests_per_frame': round(len(requests) / n, 2),
        'queued_per_frame': round(counters[QUEUED] / n, 2),
        'next_release_within_us_pct': {
            str(us): round(100 * sum(g <= us * 1000 for g in gaps) / len(requests), 1)
            for us in (2, 5, 10, 20, 40)
        },
    }


if __name__ == '__main__':
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('traces', type=Path, nargs='+', metavar='rp4-trace.bin')
    for path in parser.parse_args().traces:
        print(json.dumps(summarize(path.read_bytes())))
