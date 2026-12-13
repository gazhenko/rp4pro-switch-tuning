"""Where np134 found each game thread during a delayed guest frame.

Record only aggregate counts. Never publish the binary trace or offsets.
Diagnostic samples start only after 48 ms without QueueBuffer. Signals can
change timing and can arrive after a delay. A sample count is not CPU time.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
guest = runpy.run_path(str(HERE / 'guest_gaps.py'))
load_samples = runpy.run_path(str(HERE.parent / 'gtl/gtl.py'))['load_samples']
EVENT = guest['EVENT']
MS = guest['MS']
REGIONS = {185: 'translated', 186: 'prelude', 187: 'monitor', 188: 'native', 189: 'other'}


def report(bench, raw, threads, samples):
    data = guest['report'](bench, raw, threads, samples)
    roles = dict(threads)
    cores = [f'CPUCore_{i}' for i in range(3)]
    start = bench['t0_ns']
    end = start + round(sum(bench['frametimes_ms']) * MS)
    markers, queue, points = [], [], []
    for ns, tid, kind, phase, value, _ in EVENT.iter_unpack(raw):
        if phase != 2:
            continue
        if kind == 184:
            markers.append((ns, value))
        if not start <= ns <= end:
            continue
        if kind == guest['QUEUE']:
            queue.append(ns)
        if kind in REGIONS:
            if roles.get(tid) not in cores:
                raise ValueError('Sample from an unexpected thread')
            points.append((ns, roles[tid], kind, value))
    if len(markers) != 1 or markers[0][0] > start or markers[0][1] != 1:
        raise ValueError('The sampler was not armed at the start of the test')
    queue.sort()
    spans = [(a, b) for a, b in zip(queue, queue[1:]) if b - a >= 50 * MS]
    assert len(spans) == len(data['gaps'])
    used = 0
    for gap, (a, b) in zip(data['gaps'], spans):
        counts = {name: Counter() for name in cores}
        for ns, role, kind, value in points:
            if a + 48 * MS <= ns < b:
                counts[role][kind, value] += 1
                used += 1
        # Repeated translated offsets within one core suggest a loop.
        # Physical code addresses differ across cores, launches and builds.
        gap['samples'] = {}
        for role, ctr in counts.items():
            regions = Counter()
            for (k, _), n in ctr.items():
                regions[REGIONS[k]] += n
            regions['most_repeated_translated'] = max(
                (n for (k, _), n in ctr.items() if k == 185), default=0)
            # In the np134 generated routine these are LDAXR and the
            # test for a nonzero lock word. They are a subset of monitor.
            regions['monitor_load_or_test'] = ctr[187, 12] + ctr[187, 16]
            gap['samples'][role] = dict(regions)
    data['samples_in_gaps'] = used
    data['samples_outside_gaps'] = len(points) - used
    return data


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('bench', 'trace', 'usage'):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    print(json.dumps(report(json.loads(args.bench.read_text()), args.trace.read_bytes(),
                            *load_samples(args.usage)), indent=2))
