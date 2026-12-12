#!/usr/bin/env python3
"""Compare concurrent graphics submissions and presentation on Eden RP4.

Read a local rp4-trace.bin. Event 9 begins before the normal queue lock.
In the np68 experiment, markers 60 (ready, argument is time to deadline
in microseconds), 61 (early lock request) and 62 (early lock acquired)
let us count delay from the deadline, including a lock wait that starts
before event 9. Overlap alone cannot establish the reason for a stall.
"""
import argparse
from bisect import bisect_right
import json
from pathlib import Path
import runpy
import statistics

presentation = runpy.run_path(str(Path(__file__).with_name('presentation.py')))
EVENT = presentation['EVENT']


def summary(values):
    if not values:
        return None
    values = sorted(v / 1e6 for v in values)
    return dict(n=len(values), mean_ms=round(statistics.mean(values), 3),
                median_ms=round(statistics.median(values), 3),
                p95_ms=round(values[int(.95 * len(values))], 3),
                max_ms=round(values[-1], 3), over_3ms=sum(v > 3 for v in values))


def intersection(spans, ends, begin, finish):
    """Accumulate intersections of two half-open intervals, with no double counting."""
    total = 0
    for i in range(bisect_right(ends, begin), len(spans)):
        a, b = spans[i]
        if a >= finish:
            break
        total += min(finish, b) - max(begin, a)
    return total


def analyze(data):
    present = list(presentation['spans'](data))
    submissions = list(presentation['spans'](data, event=10))
    if not present or not submissions:
        raise ValueError('Expected complete submission and presentation calls')
    ends = [b for _, b in submissions]
    if any(b > c for (_, b), (c, _) in zip(submissions, submissions[1:])):
        raise ValueError('Overlapping submissions')
    elapsed, overlap = [], []
    for a, b in present:
        elapsed.append(b-a)
        overlap.append(intersection(submissions, ends, a, b))
    result = dict(submits=len(submissions), present=summary(elapsed),
                  submit_overlap=summary(overlap),
                  remainder=summary([duration-delay for duration, delay in zip(elapsed, overlap)]))
    # Match only complete marker sequences. A trace can begin mid-frame.
    ready = lock_start = acquired = deadline = None
    budget, from_target, after_target, lock_wait, held_early = [], [], [], [], []
    submit_age = []
    for t, _, event, phase, arg, _ in EVENT.iter_unpack(data):
        if event == 60 and phase == 2:
            ready, deadline = t, t + 1000 * arg
            lock_start = acquired = None
        if ready is None:
            continue
        if event == 61 and phase == 2:
            lock_start = t
        elif event == 62 and phase == 2:
            acquired = t
        elif event == 9 and phase == 1:
            if (lock_start is None) != (acquired is None):
                raise ValueError('Incomplete early lock sequence')
            if acquired is not None:
                if not ready <= lock_start <= acquired <= t:
                    raise ValueError('Invalid order of lock events')
                lock_wait.append(acquired-lock_start)
                held_early.append(max(0, deadline-acquired))
            budget.append(deadline-ready)
            from_target.append(max(0, t-deadline))
            after_target.append(intersection(submissions, ends, min(deadline, t), t))
            # For a late return, how early would a queue reservation have to
            # start to precede the submission already running at the deadline?
            # Record only the observed span. Earlier locking can change it.
            if t - deadline > 3_000_000:
                i = bisect_right(ends, deadline)
                if i < len(submissions) and submissions[i][0] <= deadline:
                    submit_age.append(deadline - submissions[i][0])
            ready = None
    if budget:
        result.update(pacing_wait_available=summary(budget), lock_wait=summary(lock_wait),
                      held_before_target=summary(held_early), target_to_return=summary(from_target),
                      overlap_after_target=summary(after_target),
                      active_submit_age_for_late_returns=summary(submit_age))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    print(json.dumps(analyze(parser.parse_args().trace.read_bytes()), indent=2))
