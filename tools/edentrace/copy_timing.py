"""Where the Android present thread spends long refresh intervals.

Reads an Eden trace and simultaneous SurfaceFlinger history. On the np80
experiment, also split the transfer submission from its host fence wait and
verify the scheduler tick that was saved for the next image acquisition.
"""
import argparse
from bisect import bisect_right
from collections import defaultdict
import json
from pathlib import Path
import runpy
import statistics

display = runpy.run_path(str(Path(__file__).with_name('display.py')))
presentation = display['presentation']
EVENT = presentation['EVENT']
COPY, ACQUIRE, PRESENT = 7, 8, 9
MARKERS = (93, 96, 97, 98, 94, 95, 99)


def frames(data):
    """Return only complete copy spans, rejecting mismatched or reordered markers."""
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated trace')
    active = None
    thread = None
    for ns, tid, kind, phase, arg, _ in EVENT.iter_unpack(data):
        if kind not in (COPY, ACQUIRE, PRESENT) and kind not in MARKERS:
            continue
        if thread is None:
            thread = tid
        if thread != tid:
            raise ValueError('Mixed presentation threads')
        if kind == COPY and phase == 0:
            if active is not None:
                raise ValueError('Nested copy')
            active = {}
        if active is None:
            continue
        key = kind if phase == 2 else (kind, phase)
        if key in active:
            raise ValueError('Repeated frame marker')
        active[key] = ns, arg
        if key != (COPY, 1):
            continue
        expected = [(COPY, 0), (ACQUIRE, 0), (ACQUIRE, 1),
                    (PRESENT, 0), (PRESENT, 1), (COPY, 1)]
        tagged = any(k in active for k in MARKERS)
        if tagged:
            expected[3:3] = MARKERS[1:]
            expected.insert(2, MARKERS[0])
        times = [t for t, _ in active.values()]
        if list(active) != expected or times != sorted(times):
            raise ValueError('Incomplete or out-of-order copy markers')
        yield active
        active = None


def summary(values):
    ms = sorted(t / 1e6 for t in values)
    return dict(mean_ms=round(statistics.mean(ms), 3), p99_ms=round(ms[int(len(ms)*.99)], 3),
                max_ms=round(ms[-1], 3), over_5ms=sum(x > 5 for x in ms))


def analyze(data, raw, refresh_ns=16_661_000):
    spans = list(frames(data))
    calls = list(presentation['spans'](data))
    coverage = display['compare'](calls, raw, refresh_ns)
    if not spans or len({93 in item for item in spans}) != 1:
        raise ValueError('Missing copies or mixed instrumentation')
    tagged = 93 in spans[0]
    stages = {}
    delta = []
    replaced = reused = 0
    recorded = set()
    for item in spans:
        def time(key):
            return item[key][0]
        a, b = time((PRESENT, 0)), time((PRESENT, 1))
        metrics = dict(acquire=time((ACQUIRE, 1)) - time((ACQUIRE, 0)),
                       to_present=a - time((COPY, 0)), present=b-a)
        if tagged:
            previous, ready, locked, submitted, sampled, frame, saved = [item[k][1] for k in MARKERS]
            if not (ready == locked == submitted == frame and 0 < frame <= sampled and
                    saved in (frame, sampled)):
                raise ValueError('Wrong frame or scheduler tick')
            # Some images were last presented before recording began.
            reused += previous in recorded
            recorded.add(saved)
            delta.append(sampled - frame)
            replaced += saved < sampled
            metrics.update(mutex=time(97)-time(96), submit=time(98)-time(97),
                           fence_and_wakeup=time(94)-time(98), pacing=a-time(99))
        stages[a] = metrics
    begins = [a for a, _ in calls]
    groups = defaultdict(list)
    prev = None
    for timestamp, request in display['timestamps'](raw):
        i = -1 if request is None else bisect_right(begins, request) - 1
        if i < 0 or request > calls[i][1]:
            prev = None
            continue
        if prev and i == prev[0]+1 and begins[i] in stages:
            refreshes = round((timestamp-prev[1])/refresh_ns)
            key = str(refreshes) if refreshes < 4 else '4+'
            groups[key].append(stages[begins[i]])
        prev = i, timestamp
    if not groups:
        raise ValueError('No complete overlapping intervals')

    def report(rows):
        return dict(intervals=len(rows), **{k: summary([r[k] for r in rows]) for k in rows[0]})

    result = dict(matched_calls=coverage['matched'], complete_copies=len(spans),
                  all_copies=report(list(stages.values())),
                  by_refreshes={k: report(rows) for k, rows in sorted(groups.items())})
    if tagged:
        result.update(replaced=replaced, prior_tick_seen=reused, later_sampled=sum(d > 0 for d in delta),
                      median_ticks_ahead=statistics.median(delta), max_ticks_ahead=max(delta))
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    cli.add_argument('latency', type=Path)
    args = cli.parse_args()
    print(json.dumps(analyze(args.trace.read_bytes(), args.latency.read_text()), indent=2))
