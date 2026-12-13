"""Measure Dynarmic block compilation with diagnostic builds np114 or np116.

This covers all complete blocks in the Eden capture, including both sides
of the display window. Elapsed times include preemption. In np116, the
three extra IR components are included in the IR total. The JIT run
timer also includes compilation. Do not add overlapping durations.
"""
import argparse
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import runpy
import struct

EVENT = struct.Struct('<QIHHII')
STAGES = ('ir', 'emit', 'entries', 'reverse', 'info', 'link', 'relink',
          'icache', 'range', 'tail')
SPLIT = ('translate', 'get_set_dce', 'other_ir')
ROLES = {f'CPUCore_{i}' for i in range(4)}


def ms(ns):
    return round(ns / 1_000_000, 6)


def initial_fragment(raw, start):
    # A trace can start partway through an active compilation. Only
    # allow a contiguous, ordered suffix at the start of the file,
    # ending strictly before the first measured display interval.
    ns, tid, kind, phase, _, _ = EVENT.unpack_from(raw)
    if start is None or phase != 2 or not 161 <= kind <= 169:
        return 0
    suffix = [(k, 2) for k in range(kind, 170)] + [(160, 1)]
    if len(raw) < len(suffix) * EVENT.size:
        raise ValueError('Unfinished leading fragment')
    for i, (expected, p) in enumerate(suffix):
        t, thread, k, ph, _, _ = EVENT.unpack_from(raw, i * EVENT.size)
        if (thread, k, ph) != (tid, expected, p) or not ns <= t < start:
            raise ValueError('Invalid or overlapping initial JIT fragment')
        ns = t
    return len(suffix)


def report(raw, threads, display_start=None):
    if not raw or len(raw) % EVENT.size or len(raw) >= (1 << 20) * EVENT.size:
        raise ValueError('Empty, truncated or saturated Eden trace')
    skipped = initial_fragment(raw, display_start)
    raw = memoryview(raw)[skipped * EVENT.size:]
    names = dict(threads)
    active, refs, owners = {}, {}, {}
    counts, runs = Counter(), Counter()
    total, peak, growth = {}, {}, []
    clears = invalidations = 0
    # Keep insertion order for events in the same clock tick.
    queue = sorted(e[0] for e in EVENT.iter_unpack(raw) if e[2:4] == (13, 2))
    events = (e for e in EVENT.iter_unpack(raw) if 160 <= e[2] <= 174)
    for ns, tid, kind, phase, arg, _ in sorted(events, key=lambda event: event[0]):
        if kind in (170, 171):
            if phase == 0:
                clears += kind == 170
                invalidations += kind == 171
                if kind == 170:
                    refs.pop(tid, None)
            continue
        role = names.get(tid)
        if role not in ROLES or owners.setdefault(role, tid) != tid:
            raise ValueError('Unknown or ambiguous compiler thread')
        if kind == 174 and phase == 2:
            runs[role] = max(runs[role], arg)
            continue
        if kind == 160 and phase == 0 and tid not in active:
            active[tid] = [(kind, ns, arg)]
            continue
        if tid not in active:
            raise ValueError('JIT stage without start')
        if kind == 160 and phase == 1:
            span = active.pop(tid)
        elif kind != 160 and phase == 2:
            active[tid].append((kind, ns, arg))
            continue
        else:
            raise ValueError('Invalid stage or nested block')
        detail = {}
        if len(span) == 12 and [e[0] for e in span[1:3]] == [172, 173]:
            detail = {k: b[1] - a[1] for k, a, b in zip(SPLIT, span, span[1:])}
            del span[1:3]
        if [e[0] for e in span] != list(range(160, 170)):
            raise ValueError('Incomplete JIT block')
        stamps = [e[1] for e in span] + [ns]
        elapsed = {k: b - a for k, a, b in zip(STAGES, stamps, stamps[1:])}
        elapsed.update(detail)
        counts[role] += 1
        total.setdefault(role, Counter()).update(elapsed)
        maxima = peak.setdefault(role, Counter())
        for key, dt in elapsed.items():
            maxima[key] = max(maxima[key], dt)
        # Only 166 and 167 carry the count of reference sets. 165
        # carries a different table's size. Never infer a first crossing.
        for idx, stage in ((6, 'link'), (7, 'relink')):
            new = span[idx][2]
            old = refs.get(tid)
            if old is not None and old <= 2**18 < new:
                row = dict(core=role, before=old, after=new, stage=stage, ms=ms(elapsed[stage]))
                j = bisect_right(queue, stamps[idx - 1])
                if 0 < j < len(queue) and stamps[idx] <= queue[j]:
                    row['guest_ms'] = ms(queue[j] - queue[j - 1])
                growth.append(row)
            refs[tid] = new
    if active or not counts:
        raise ValueError('Missing or unfinished JIT blocks')
    cores = {}
    for role in sorted(counts):
        cores[role] = dict(blocks=counts[role],
                           sum_ms={k: ms(v) for k, v in total[role].items()},
                           max_ms={k: ms(v) for k, v in peak[role].items()},
                           longest_run_ms=runs[role] / 1000 if role in runs else None)
    result = dict(blocks=sum(counts.values()), clears=clears,
                  invalidations=invalidations, growth=growth, cores=cores)
    if skipped:
        result['skipped_initial_records'] = skipped
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('trace', type=Path)
    cli.add_argument('usage', type=Path)
    cli.add_argument('--bench', type=Path,
                     help='Permit an initial partial block ending before this display window')
    args = cli.parse_args()
    gtl = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'gtl/gtl.py'))
    roles, _ = gtl['load_samples'](args.usage)
    start = json.loads(args.bench.read_text())['t0_ns'] if args.bench else None
    print(json.dumps(report(args.trace.read_bytes(), roles, start), indent=2))
