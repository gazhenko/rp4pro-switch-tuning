"""Measure G77 draw-size selection during a bracketed benchmark.

Read a private, single-process MESA log in adb logcat -v threadtime format.
The bracket uses the device clock just before and after the whole walk
(including screenshots). Only consecutive counter records guaranteed to
fall inside the timed portion contribute. Use the device's time zone.
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

STEP = 262144
LINE = re.compile(
    r"^(\d\d-\d\d \d\d:\d\d:\d\d\.\d+)\s+(\d+)\s+(\d+)\s+I MESA\s*:\s*"
    r"rp4: dual draws (\d+)/(\d+) inputs (\d+)/(\d+) words (\d+)/(\d+)$"
)


def summarize(log, start, stop, duration, zone):
    if not 0 < duration <= stop - start < 2 * duration:
        raise ValueError("Need a valid bracket and positive timed duration")
    # The timed portion starts no later than stop - duration and ends
    # no earlier than start + duration. Allow for millisecond timestamps.
    lo, hi = stop - duration + 0.001, start + duration - 0.001
    date = datetime.fromtimestamp(start, zone)
    if date.year != datetime.fromtimestamp(stop, zone).year:
        raise ValueError("Split the run at the year boundary")
    rows = []
    for line in log.splitlines():
        if "rp4: dual draws " not in line:
            continue
        m = LINE.fullmatch(line)
        if not m:
            raise ValueError("Invalid driver counter line")
        when = datetime.strptime(f"{date.year}-{m[1]}", "%Y-%m-%d %H:%M:%S.%f")
        t = when.replace(tzinfo=zone).timestamp()
        if lo <= t <= hi:
            rows.append((t, (m[2], m[3]), tuple(map(int, m.groups()[3:]))))
    if len(rows) < 2 or len({thread for _, thread, _ in rows}) != 1:
        raise ValueError("Need consecutive reports from a single worker")
    for (a, _, x), (b, _, y) in zip(rows, rows[1:]):
        if not a < b or y[1] - x[1] != STEP:
            raise ValueError("Reports out of order or missing")
        for i in (0, 2, 4):
            if x[i] > x[i + 1] or not 0 <= y[i] - x[i] <= y[i + 1] - x[i + 1]:
                raise ValueError("Inconsistent selection counters")
    values = [b - a for a, b in zip(rows[0][2], rows[-1][2])]
    result = dict(intervals=len(rows) - 1, seconds=round(rows[-1][0] - rows[0][0], 3))
    for i, label in enumerate(("draws", "inputs", "words")):
        selected, eligible = values[2 * i:2 * i + 2]
        if not eligible:
            raise ValueError(f"No eligible {label}")
        result[label] = dict(selected=selected, eligible=eligible,
                             pct=round(100 * selected / eligible, 2))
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
