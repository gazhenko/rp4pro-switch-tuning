#!/usr/bin/env python3
"""replay.py <panvk-atrace.txt> <unstripped libyuzu-android.so>
What-if replay of a PanVK atom trace (debug.mesa.panvk.rp4.atrace) with its .stk file.

Every job keeps the run time and the place in its slot's order that it had in the trace.
Each scenario removes some dependency edges and the schedule is recomputed. Run times do
not grow when slots overlap more, so the gains are upper bounds.

"Queued ahead" ignores when the CPU sent each job, which is the GPU's own pace for the
traced work. "Done earlier" keeps the real send times and reports how much sooner each
frame's present job would finish.

Needs llvm-readelf and llvm-symbolizer on PATH."""
import collections
import runpy
import subprocess
import sys
from pathlib import Path

CLASSES = (
    ('BufferCacheRuntime::CopyBuffer', None),  # split below by call site
    ('QueryCacheRuntime', 'query'),
    ('DownloadMemory', 'download'),
    ('DispatchCompute', 'dispatch'),
    ('CopyBufferToImage', 'texupload'),
    ('CopyImage', 'copyimage'),
    ('CopyToSwapchain', 'present'),
    ('RequestRenderpass', 'pass'),
    ('BeginRenderPass', 'pass'),
)


def classify(name):
    """Kind of work from the symbolized call site of the batch that opened the job."""
    if not name:
        return 'nosite'
    for needle, kind in CLASSES:
        if needle in name:
            if kind is None:
                # In-order copies go through Scheduler::Record; the upload command buffer's
                # copies are recorded directly.
                return 'bufcopy-inorder' if 'Scheduler::Record<' in name else 'bufcopy-early'
            return kind
    return 'other'


def prepare(atoms):
    """Give every job its slot predecessor and run time. Returns jobs in completion order."""
    for i, a in enumerate(atoms):
        a['i'] = i
    order = sorted(atoms, key=lambda a: (a['c'], a['i']))
    prev = {}
    for a in order:
        if a['k'] == 'dep':  # dependency-only job: no slot, done once its inputs are
            a['dur'] = a['c'] - a['ready']
            a['sp'] = None
            continue
        p = prev.get(a['k'])
        start = max(a['ready'], p['c'] if p else 0)
        a['dur'] = max(0, a['c'] - start)
        a['sp'] = p
        prev[a['k']] = a
    return order


def through(dep, look):
    """A job's real dependencies, looking through dependency-only joins when asked to."""
    if dep is None or dep.get('c') is None or 'dur' not in dep:
        return []
    if dep['k'] == 'dep' and look:
        out = []
        for inner in dep['dep_recs']:
            out += through(inner, look)
        return out
    return [dep]


def simulate(order, drop=None, keep_flush=True):
    """End time of every job. drop(job, dependency) returning True removes that edge."""
    end = {}
    for a in order:
        t = a['f'] if keep_flush else 0
        filt = drop is not None and a['k'] != 'dep'
        for dep in a['dep_recs']:
            for x in through(dep, filt):
                if filt and drop(a, x):
                    continue
                t = max(t, end.get(x['i'], 0))
        if a['sp'] is not None:
            t = max(t, end[a['sp']['i']])
        end[a['i']] = t + a['dur']
    return end


def is_bufcopy(a):
    return a['k'] == 'cmp' and a['cls'].startswith('bufcopy')


def copies_and(*kinds):
    """Buffer copies, query copies and the named kinds of slot 2 job skip fragment waits."""
    def drop(a, x):
        return (x['k'] == 'frag' and a['k'] == 'cmp' and
                (is_bufcopy(a) or a['cls'] == 'query' or a['cls'] in kinds))
    return drop


def sent_before_done(atoms, kind):
    """Jobs of one kind, and how many finished after the CPU had sent a later job."""
    jobs = [a for a in atoms if a['k'] == 'cmp' and a['cls'] == kind]
    by_send = sorted(a['f'] for a in atoms)
    count = 0
    for a in jobs:
        # the first send after this job's own
        lo, hi = 0, len(by_send)
        while lo < hi:
            mid = (lo + hi) // 2
            if by_send[mid] <= a['f']:
                lo = mid + 1
            else:
                hi = mid
        count += lo < len(by_send) and by_send[lo] < a['c']
    return len(jobs), count


SCENARIOS = (
    ('as traced', None),
    ('early buffer copies skip fragment waits',
     lambda a, x: a['k'] == 'cmp' and a['cls'] == 'bufcopy-early' and x['k'] == 'frag'),
    ('in-order buffer copies skip fragment waits',
     lambda a, x: a['k'] == 'cmp' and a['cls'] == 'bufcopy-inorder' and x['k'] == 'frag'),
    ('all buffer copies skip fragment waits', lambda a, x: is_bufcopy(a) and x['k'] == 'frag'),
    ('buffer and query copies skip fragment waits', copies_and()),
    ('those and compute dispatches skip fragment waits', copies_and('dispatch')),
    ('those and image downloads skip fragment waits', copies_and('download')),
    ('those, dispatches and downloads skip fragment waits', copies_and('dispatch', 'download')),
    ('only compute dispatches skip fragment waits',
     lambda a, x: a['k'] == 'cmp' and a['cls'] == 'dispatch' and x['k'] == 'frag'),
    ('only image downloads skip fragment waits',
     lambda a, x: a['k'] == 'cmp' and a['cls'] == 'download' and x['k'] == 'frag'),
    ('every slot 2 job skips fragment waits (bound)', lambda a, x: a['k'] == 'cmp' and x['k'] == 'frag'),
    ('vertex and tiler jobs skip slot 2 waits (bound)', lambda a, x: a['k'] == 'vtc' and x['k'] == 'cmp'),
    ('vertex and tiler jobs skip fragment waits (bound)', lambda a, x: a['k'] == 'vtc' and x['k'] == 'frag'),
    ('no waits between slots (bound)', lambda a, x: a['k'] != x['k']),
)


def symbolize(atoms, elf):
    addrs = sorted({a['site'] for a in atoms if a['site']})
    if not addrs:
        return {}
    out = subprocess.run(['llvm-symbolizer', '--obj=' + elf, '--inlines', '--demangle',
                          '--output-style=LLVM'],
                         input='\n'.join('0x%x' % x for x in addrs), capture_output=True,
                         text=True, check=True).stdout
    names = {}
    for addr, block in zip(addrs, out.strip().split('\n\n')):
        lines = block.split('\n')
        names[addr] = ' <- '.join(lines[i].split('(')[0] for i in range(0, len(lines) - 1, 2))
    return names


def main():
    trace, elf = sys.argv[1], sys.argv[2]
    read = runpy.run_path(str(Path(__file__).with_name('jobs.py')))['read']
    atoms, _, counts = read(trace, elf)
    names = symbolize(atoms, elf)
    for a in atoms:
        a['cls'] = classify(names.get(a['site']))
    order = prepare(atoms)
    presents = [a for a in atoms if a['cls'] == 'present' and a['k'] == 'frag']
    frames = max(len(presents), 1)
    span = (order[-1]['c'] - min(a['q'] for a in atoms)) / 1e6
    print(f"jobs {len(atoms)} over {span:.0f} ms, {len(presents)} present jobs; "
          f"call sites matched {counts['matched']}")
    kinds = collections.Counter((a['k'], a['cls']) for a in atoms)
    print('jobs by slot and call site: ' +
          ', '.join(f"{k}/{c} {n}" for (k, c), n in sorted(kinds.items(), key=lambda x: -x[1])))
    print(f"{'scenario':52s} {'queued ahead ms':>15s} {'ms/frame':>9s} {'change':>7s} "
          f"{'done earlier ms mean':>21s} {'median':>7s}")
    base = None
    for name, drop in SCENARIOS:
        ahead = max(simulate(order, drop, False).values()) / 1e6
        end = simulate(order, drop, True)
        lead = sorted((p['c'] - end[p['i']]) / 1e6 for p in presents) or [0.0]
        base = base or ahead
        print(f"{name:52s} {ahead:15.0f} {ahead / frames:9.2f} {100 * (ahead - base) / base:+6.1f}% "
              f"{sum(lead) / len(lead):21.2f} {lead[len(lead) // 2]:7.2f}")
    held = collections.defaultdict(lambda: [0, 0, 0.0])
    for a in atoms:
        if a['k'] != 'cmp':
            continue
        deps = [x for d in a['dep_recs'] for x in through(d, True)]
        frag = [x for x in deps if x['k'] == 'frag']
        rest = [x for x in deps if x['k'] != 'frag']
        row = held[a['cls']]
        row[0] += 1
        if frag:
            row[1] += 1
            other = max([a['f'], a['sp']['c'] if a['sp'] else 0] + [x['c'] for x in rest])
            row[2] += max(0, max(x['c'] for x in frag) - other) / 1e6
    print('slot 2 jobs: kind, count, with a fragment dependency, ms held by fragment work alone')
    for kind, (n, nf, ms) in sorted(held.items(), key=lambda x: -x[1][2]):
        print(f"  {kind:16s} {n:6d} {nf:6d} {ms:8.1f}")
    n, early = sent_before_done(atoms, 'download')
    print(f"downloads: {n}, of which {early} finished after the CPU had sent a later job")


if __name__ == '__main__':
    main()
