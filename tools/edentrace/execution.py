"""Summarize the 32-bit guest execution probes from np124 and np128.

Each row corresponds to a >=50 ms guest interval in guest_gaps.py. Times
are elapsed on the host, including any descheduling. Runs below 1 ms do
not emit an event. The scheduler event counts preemption callbacks, even
if no task was switched. Arrays are ordered by CPUCore_0, 1 and 2.

The optional synchronization counters use reports ending in the central
70% of each gap. They can include partial groups outside the interval and
miss incomplete groups. _k fields are approximate thousands of operations.
Lock time includes the timer cost. Each report sums 32 samples, one in
every 64 acquisitions. The four syscall groups are mutex, condition,
sleep/wait and other, each capped at 255 per reporting period.
"""
import argparse
from bisect import bisect_left
import json
from pathlib import Path
import runpy


def summarize(events, threads, intervals):
    roles = dict(threads)
    active = {tid for _, tid, k, phase, _, _ in events if k == 177 and phase == 2}
    cores = []
    for i in range(3):
        found = [t for t in active if roles.get(t) == f'CPUCore_{i}']
        if len(found) != 1:
            raise ValueError('Missing or ambiguous execution thread')
        cores.append(found[0])
    ticks = sorted(ns for ns, _, k, p, _, _ in events if k == 178 and p == 2)
    if len(ticks) < 2:
        raise ValueError('No scheduler timing')
    runs = [[] for _ in cores]
    reports = [[] for _ in cores]
    for n, tid, k, p, v, _ in events:
        if p != 2 or tid not in cores:
            continue
        i = cores.index(tid)
        if k == 174:
            runs[i].append((n - 1000 * v, n))
        if 179 <= k <= 183:
            reports[i].append((n, k, v))
    rows = []
    for a, b in intervals:
        if not a < b:
            raise ValueError('Unordered interval')
        longest = [max((max(0, min(b, y) - max(a, x)) for x, y in series), default=0)
                   for series in runs]
        row = dict(guest_ms=round((b - a) / 1e6, 3),
                   ticks=bisect_left(ticks, b) - bisect_left(ticks, a),
                   longest_run_ms=[round(ns / 1e6, 3) for ns in longest])
        if any(reports):
            edge = (b - a) * 15 // 100
            interior = [[(k, v) for n, k, v in group if a + edge <= n < b - edge]
                        for group in reports]
            for ev, key, scale in [(179, 'loads_k', 2048), (180, 'stores_k', 2048),
                                   (181, 'counter_reads_k', 4096)]:
                row[key] = [sum(k == ev for k, _ in group) * scale / 1000 for group in interior]
            locks = [[v for k, v in group if k == 183] for group in interior]
            row['lock_samples'] = [32 * len(group) for group in locks]
            row['sampled_lock_ns'] = [round(sum(g) / (32 * len(g)), 1) if g else None for g in locks]
            row['svc_counts'] = [[sum((v >> s) & 255 for k, v in g if k == 182)
                                  for s in (0, 8, 16, 24)] for g in interior]
        rows.append(row)
    return dict(scheduler_ticks=len(ticks),
                max_tick_ms=round(max(y - x for x, y in zip(ticks, ticks[1:])) / 1e6, 3),
                gaps=rows)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('bench', 'trace', 'usage'):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    path = Path(__file__).resolve()
    guest = runpy.run_path(str(path.with_name('guest_gaps.py')))
    gtl = runpy.run_path(str(path.parents[1] / 'gtl/gtl.py'))
    bench = json.loads(args.bench.read_text())
    raw = args.trace.read_bytes()
    threads, samples = gtl['load_samples'](args.usage)
    check = guest['report'](bench, raw, threads, samples)
    start = bench['t0_ns']
    end = start + round(sum(bench['frametimes_ms']) * 1e6)
    events = list(guest['EVENT'].iter_unpack(raw))
    queue = sorted(n for n, _, k, p, _, _ in events if k == 13 and p == 2 and start <= n <= end)
    spans = [(a, b) for a, b in zip(queue, queue[1:]) if b - a >= 50_000_000]
    data = summarize(events, threads, spans)
    if [g['guest_ms'] for g in data['gaps']] != [g['guest_ms'] for g in check['gaps']]:
        raise ValueError('Inconsistent intervals')
    print(json.dumps(data, indent=2))
