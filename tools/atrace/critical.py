#!/usr/bin/env python3
"""critical.py <panvk-atrace.txt> <unstripped libyuzu-android.so>
Where a replayed PanVK job trace spends its time, and which waits are left once slot 2
work stops waiting for fragment jobs.

Uses the replay of replay.py: every job keeps its run time and its place in its slot's
order, send times are ignored and run times do not grow when slots overlap more. All
figures are therefore the GPU's own pace for the traced work and every gain is an upper
bound. Completion times in the trace are when the driver read them, so single jobs can
show no run time at all; only sums over many jobs mean anything.

Prints, per frame: run time by slot, the run time on the critical path for three
schedules, the frame time when one more kind of wait is removed on top of the np149
schedule, the frame time when vertex jobs do not wait for image downloads or the
downloads are left out, and the frame time for other tiler heap counts (a vertex job
waits for the fragment job of the pass that last used its heap).

Needs llvm-readelf and llvm-symbolizer on PATH."""
import collections
import runpy
import sys
from pathlib import Path

replay = runpy.run_path(str(Path(__file__).with_name('replay.py')))
through = replay['through']


def critical(order, drop=None):
    """(end of the last job, run time by slot on the path that set it)."""
    end, why = {}, {}
    for a in order:
        t, src = 0, None
        filt = drop is not None and a['k'] != 'dep'
        for dep in a['dep_recs']:
            for x in through(dep, filt):
                if filt and drop(a, x):
                    continue
                if end.get(x['i'], 0) > t:
                    t, src = end[x['i']], x
        if a['sp'] is not None and end[a['sp']['i']] >= t:
            t, src = end[a['sp']['i']], a['sp']
        end[a['i']] = t + a['dur']
        why[a['i']] = src
    a = max(order, key=lambda a: end[a['i']])
    total = end[a['i']]
    run = collections.Counter()
    while a is not None:
        run[a['k']] += a['dur']
        a = why[a['i']]
    return total, run


def heap_waits(atoms, order):
    """Vertex jobs' waits for an earlier pass's fragment job, as
    {vertex job index: (dependency index, position of its own fragment job)}."""
    frags = [a for a in order if a['k'] == 'frag']
    pos = {a['i']: n for n, a in enumerate(frags)}
    own = {}
    for a in frags:
        for dep in a['dep_recs']:
            for x in through(dep, True):
                if x['k'] == 'vtc':
                    own[x['i']] = pos[a['i']]
    found = []
    for a in atoms:
        if a['k'] != 'vtc' or a['i'] not in own:
            continue
        for dep in a['dep_recs']:
            for x in through(dep, True):
                if x['k'] == 'frag':
                    found.append((a['i'], x['i'], own[a['i']], own[a['i']] - pos[x['i']]))
    if not found:
        return {}, frags, 0
    usual = collections.Counter(d for _, _, _, d in found).most_common(1)[0][0]
    return ({v: (x, mine) for v, x, mine, d in found if abs(d - usual) <= 1 and d > 0},
            frags, usual)


def with_heaps(atoms, order, heaps, drop=None):
    """End of the last job when each heap wait points `heaps` passes back (0: no wait)."""
    waits, frags, _ = heap_waits(atoms, order)
    end = {}
    for a in atoms:  # submission order: every input was submitted earlier
        if 'dur' not in a:
            continue
        t = 0
        filt = a['k'] != 'dep'
        for dep in a['dep_recs']:
            for x in through(dep, filt):
                if filt and drop is not None and drop(a, x):
                    continue
                if filt and a['i'] in waits and waits[a['i']][0] == x['i']:
                    if not heaps or waits[a['i']][1] - heaps < 0:
                        continue
                    x = frags[waits[a['i']][1] - heaps]
                t = max(t, end[x['i']])
        if a['sp'] is not None:
            t = max(t, end[a['sp']['i']])
        end[a['i']] = t + a['dur']
    return max(end.values())


def both(first, second):
    return lambda a, x: first(a, x) or second(a, x)


def without(order, kind, drop=None, pass_on=True):
    """End of the last job when the slot 2 jobs of one kind are left out.

    They take no time and wait only for their place in slot 2's order. With pass_on, a job
    that waited for one waits for the slot 2 work before it instead, which the same wait
    may also have stood for. Without, such waits go too: a bound, not a schedule."""
    gone = [a for a in order if a['k'] == 'cmp' and a['cls'] == kind]
    kept = [a['dur'] for a in gone]
    rule = lambda a, x: a['k'] == 'cmp' and a['cls'] == kind
    if not pass_on:
        rule = both(rule, lambda a, x: x['k'] == 'cmp' and x['cls'] == kind)
    if drop is not None:
        rule = both(rule, drop)
    for a in gone:
        a['dur'] = 0
    try:
        return max(replay['simulate'](order, rule, False).values())
    finally:
        for a, dur in zip(gone, kept):
            a['dur'] = dur


NP149 = replay['copies_and']('dispatch', 'download')
MORE = (
    ('vertex jobs skip waits on image downloads',
     lambda a, x: a['k'] == 'vtc' and x['k'] == 'cmp' and x['cls'] == 'download'),
    ('vertex jobs skip waits on compute dispatches',
     lambda a, x: a['k'] == 'vtc' and x['k'] == 'cmp' and x['cls'] == 'dispatch'),
    ('vertex jobs skip waits on buffer copies',
     lambda a, x: a['k'] == 'vtc' and replay['is_bufcopy'](x)),
    ('vertex jobs skip waits on texture uploads',
     lambda a, x: a['k'] == 'vtc' and x['k'] == 'cmp' and x['cls'] == 'texupload'),
    ('vertex jobs skip every slot 2 wait (bound)',
     lambda a, x: a['k'] == 'vtc' and x['k'] == 'cmp'),
    ('buffer copies skip waits on vertex jobs',
     lambda a, x: replay['is_bufcopy'](a) and x['k'] == 'vtc'),
    ('slot 2 jobs skip every vertex wait (bound)',
     lambda a, x: a['k'] == 'cmp' and x['k'] == 'vtc'),
    ('vertex jobs skip every fragment wait (bound)',
     lambda a, x: a['k'] == 'vtc' and x['k'] == 'frag'),
)


def main():
    trace, elf = sys.argv[1], sys.argv[2]
    read = runpy.run_path(str(Path(__file__).with_name('jobs.py')))['read']
    atoms, _, _ = read(trace, elf)
    names = replay['symbolize'](atoms, elf)
    for a in atoms:
        a['cls'] = replay['classify'](names.get(a['site']))
    order = replay['prepare'](atoms)
    frames = max(sum(a['cls'] == 'present' and a['k'] == 'frag' for a in atoms), 1)
    ms = lambda ns: ns / 1e6 / frames
    total = collections.Counter()
    count = collections.Counter()
    for a in atoms:
        total[a['k']] += a.get('dur', 0)
        count[a['k']] += 1
    print(f"frames {frames}")
    print('run time per frame, ms: ' + ', '.join(
        f"{k} {ms(total[k]):.2f} in {count[k] / frames:.1f} jobs" for k in ('vtc', 'frag', 'cmp')))
    scenarios = dict(replay['SCENARIOS'])
    print(f"{'critical path, ms per frame':56s} {'total':>6s} {'vtc':>6s} {'frag':>6s} {'cmp':>6s}")
    for name in ('as traced', 'buffer and query copies skip fragment waits',
                 'those, dispatches and downloads skip fragment waits'):
        end, run = critical(order, scenarios[name])
        print(f"{name:56s} {ms(end):6.2f} {ms(run['vtc']):6.2f} {ms(run['frag']):6.2f} "
              f"{ms(run['cmp']):6.2f}")
    base = max(replay['simulate'](order, NP149, False).values())
    print(f"{'on top of the last schedule':56s} {'ms/frame':>8s} {'change':>7s}")
    for name, extra in MORE:
        end = max(replay['simulate'](order, both(NP149, extra), False).values())
        print(f"{name:56s} {ms(end):8.2f} {100 * (end - base) / base:+6.1f}%")
    print(f"{'image downloads, on each schedule above':56s} {'ms/frame':>8s} {'change':>7s}")
    skip = lambda a, x: a['k'] == 'vtc' and x['k'] == 'cmp' and x['cls'] == 'download'
    for name in ('as traced', 'buffer and query copies skip fragment waits',
                 'those, dispatches and downloads skip fragment waits'):
        drop = scenarios[name]
        start = max(replay['simulate'](order, drop, False).values())
        print(f"{name:56s} {ms(start):8.2f}")
        for label, end in (
                ('  vertex jobs do not wait for them',
                 max(replay['simulate'](order, skip if drop is None else both(drop, skip),
                                        False).values())),
                ('  left out', without(order, 'download', drop)),
                ('  left out, waits on them removed too (bound)',
                 without(order, 'download', drop, False))):
            print(f"{label:56s} {ms(end):8.2f} {100 * (end - start) / start:+6.1f}%")
    _, _, usual = heap_waits(atoms, order)
    print(f"tiler heaps in the trace: {usual}")
    print(f"{'ms per frame by tiler heap count':34s} " +
          ' '.join(f"{h or 'none':>6}" for h in (4, 8, 16, 32, 64, 0)))
    for name, drop in (('as traced', None), ('the last schedule above', NP149)):
        print(f"{name:34s} " + ' '.join(
            f"{ms(with_heaps(atoms, order, h, drop)):6.2f}" for h in (4, 8, 16, 32, 64, 0)))


if __name__ == '__main__':
    main()
