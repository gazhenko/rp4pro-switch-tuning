#!/usr/bin/env python3
"""Summarize host staging-buffer readbacks in np87 and np88 by completed composite interval."""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

EVENT = runpy.run_path(str(Path(__file__).with_name('presentation.py')))['EVENT']
COMPOSITE, CANDIDATE, GROUP, SIZE = 5, 118, 119, 120
REJECT, INFO, LINEAR, ALIGNED, CAPACITY, OFFSET, REPEATED = range(121, 128)


def analyze(data):
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated trace')
    stamps = [(ns, tid, i) for i, (ns, tid, kind, phase, _, _) in enumerate(EVENT.iter_unpack(data))
              if kind == COMPOSITE and phase == 0]
    if len(stamps) < 2 or any(a[0] >= b[0] or a[1] != b[1] for a, b in zip(stamps, stamps[1:])):
        raise ValueError('Need ordered composites on one thread')
    rows = memoryview(data)[stamps[0][2]*EVENT.size:stamps[-1][2]*EVENT.size]
    candidates, groups = Counter(), Counter()
    checks = {}
    pending = recording = total_bytes = 0
    for _, tid, k, phase, arg, _ in EVENT.iter_unpack(rows):
        if k == COMPOSITE and phase == 0:
            if recording:
                raise ValueError('Missing staging size')
            pending = 0
        if not CANDIDATE <= k <= REPEATED:
            continue
        if tid != stamps[0][1] or phase != 2 or (recording and k != SIZE):
            raise ValueError('Bad thread, phase or marker order')
        if k >= REJECT:
            if not pending:
                raise ValueError('Check outside candidate')
            if k == REPEATED and not 0 < arg < pending:
                raise ValueError('Repeated source index outside group')
            if k == REJECT:
                if not 1 <= arg <= 5:
                    raise ValueError('Unknown fallback reason')
                pending = 0
            checks.setdefault(k, Counter())[arg] += 1
        elif k == CANDIDATE:
            if not 2 <= arg <= 16:
                raise ValueError('Invalid candidate count')
            pending = arg
            candidates[arg] += 1
        elif k == GROUP:
            if not pending or arg != pending:
                raise ValueError('Group does not match candidate')
            groups[arg] += 1
            recording, pending = arg, 0
        else:
            if not recording or arg < recording*64 or arg % 64:
                raise ValueError('Invalid staging range')
            total_bytes += arg
            recording = 0
    if not candidates or recording:
        raise ValueError('Missing readback markers')
    images = sum(n*times for n, times in groups.items())
    if checks:
        rejected = sum(checks.get(REJECT, {}).values())
        if rejected + sum(groups.values()) != sum(candidates.values()):
            raise ValueError('Incomplete group decisions')
    return dict(composite_intervals=len(stamps)-1, candidates=dict(candidates),
                grouped=dict(groups), images=images, aligned_bytes=total_bytes,
                barrier_calls_avoided=2*(images-sum(groups.values())),
                **({'checks': checks} if checks else {}))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    print(json.dumps(analyze(cli.parse_args().trace.read_bytes()), indent=2, sort_keys=True))
