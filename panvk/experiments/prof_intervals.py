"""Summarize complete two-second RP4 PanVK profiler intervals inside a walk.

Input is a private single-process Android threadtime log. Pass the device
timestamps immediately before and after the benchmark including setup and
screenshots, and the minimum duration of the timed part. Output contains
only aggregate counters. Submit and batch times overlap and include waits.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

PREFIX = r"(\d\d-\d\d \d\d:\d\d:\d\d\.\d+)\s+(\d+)\s+(\d+)\s+I MESA\s*:\s*"
COPIES = re.compile(
    PREFIX + r"rp4 ubo copies (\d+)/s (\d+\.\d+) MB/s \(avg (\d+) B\) "
    r"cache hits (\d+)/s word-reads (\d+)/s"
)
PROFILE = re.compile(
    PREFIX + r"rp4 prof ms/s \(calls/s\): draw (\d+\.\d+) \((\d+)\) .*?"
    r"submit (\d+\.\d+) \((\d+)\) .*?batch (\d+\.\d+) \((\d+)\); .*?"
    r"job ioctls (\d+)/s joins (\d+)/s alloc-stalls (\d+)/s; .*"
)
FIELDS = ("copies_s", "MB_s", "mean_bytes", "hits_s", "word_reads_s",
          "draw_ms_s", "draws_s", "submit_ms_s", "submits_s", "batch_ms_s",
          "batches_s", "job_ioctls_s", "joins_s", "allocation_misses_s")


def summarize(log, start, stop, duration, zone):
    if not 0 < duration <= stop - start < 2 * duration:
        raise ValueError("Need a valid bracket and positive timed duration")
    year = datetime.fromtimestamp(start, zone).year
    if year != datetime.fromtimestamp(stop, zone).year:
        raise ValueError("Split the run at the year boundary")
    # Keep both timestamps of each pair well inside the common interval.
    lo, hi = stop - duration + 0.020, start + duration - 0.020
    records = []
    pending = None
    for line in log.splitlines():
        if "rp4 ubo copies " in line:
            pattern = COPIES
        elif "rp4 prof ms/s " in line:
            pattern = PROFILE
        else:
            continue
        match = pattern.fullmatch(line)
        if not match:
            raise ValueError("Malformed profiler record")
        stamp = datetime.strptime(f"{year}-{match[1]}", "%Y-%m-%d %H:%M:%S.%f")
        t = stamp.replace(tzinfo=zone).timestamp()
        thread = match[2], match[3]
        counts = tuple(map(float, match.groups()[3:]))
        if pattern is COPIES:
            if pending is not None:
                raise ValueError("Missing submit report")
            pending = t, thread, counts
        else:
            if pending is None:
                raise ValueError("Missing uniform report")
            u, worker, copies = pending
            if worker != thread or not 0 <= t - u < 0.010:
                raise ValueError("Mismatched profiler reports")
            if lo <= u <= t <= hi:
                # These are process-wide atomic counters, unlike the dual
                # draw counts. The next submit can run on another thread.
                records.append((u, worker[0], copies + counts))
            pending = None

    if pending is not None or len(records) < 2 or len({r[1] for r in records}) != 1:
        raise ValueError("Need complete reports from a single process")
    # Each report describes the period *ending* at that report. Omit the
    # first one because its start is outside the accepted sequence.
    sums = [0.0] * len(FIELDS)
    for (a, _, _), (b, _, counts) in zip(records, records[1:]):
        if not 1.99 <= b - a <= 2.20:
            raise ValueError("Reports missing, delayed or out of order")
        for i, value in enumerate(counts):
            sums[i] += value * (b - a)
    span = records[-1][0] - records[0][0]
    result = dict(intervals=len(records) - 1, seconds=round(span, 3))
    result.update((key, round(total / span, 2)) for key, total in zip(FIELDS, sums))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("start", type=float, help="device epoch seconds before walk")
    parser.add_argument("stop", type=float, help="device epoch seconds after walk")
    parser.add_argument("duration", type=float, help="minimum timed duration in seconds")
    parser.add_argument("zone", type=ZoneInfo, help="device time zone")
    args = parser.parse_args()
    print(json.dumps(summarize(args.log.read_text(), args.start, args.stop,
                               args.duration, args.zone), indent=2))
