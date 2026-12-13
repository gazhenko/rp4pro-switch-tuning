"""Match driver job chains to batch openers in order, even when addresses repeat."""
import subprocess


def slot(cr, js):
    if js == 2 or cr & (1 << 17):
        return 'cmp'
    if cr & 1:
        return 'frag'
    if cr & 4:
        return 'vtc'
    return 'cmp' if cr & 2 else 'dep'


def read_jobs(rows):
    live, jobs, pending = {}, [], []
    for line in rows:
        t, event, ident, core, d0, ty0, d1, ty1, js = line.split()
        t, ident, core = int(t), int(ident), int(core, 16)
        if event == 'Q':
            deps = [live.get(int(d)) for d, ty in ((d0, ty0), (d1, ty1))
                    if int(d) and int(ty)]
            job = dict(q=t, f=None, c=None, jc=None, site=None, k=slot(core, int(js)),
                       dep_recs=deps)
            live[ident] = job
            jobs.append(job)
            pending.append(job)
        elif event == 'J' and ident in live:
            if live[ident]['jc'] is not None:
                raise ValueError('Duplicate job chain record')
            live[ident]['jc'] = core
        elif event == 'F':
            for job in pending:
                job['f'] = t
            pending.clear()
        elif event == 'C' and ident in live and live[ident]['c'] is None:
            live[ident]['c'] = t
    # Retain partial jobs during alignment. The two recorders start and stop
    # at slightly different points, sometimes within a batch.
    for job in jobs:
        if job['f'] is not None and job['c'] is not None:
            job['ready'] = max([job['f']] + [d['c'] for d in job['dep_recs']
                                             if d and d['c'] is not None])
    return jobs


def alignment(queued, batches, edge=512):
    """Find a unique longest exact overlap. Never bridge an internal gap."""
    minimum = min(len(queued), len(batches))
    if not minimum:
        raise ValueError('No job chains to align')
    edge = min(edge, minimum // 2)
    scores = []
    for shift in range(-edge, edge + 1):
        i, j = max(shift, 0), max(-shift, 0)
        count = min(len(queued) - i, len(batches) - j)
        if max(len(queued), len(batches)) - count > edge:
            continue
        if queued[i] == batches[j] and queued[i:i+count] == batches[j:j+count]:
            scores.append((count, i, j))
    scores.sort(reverse=True)
    if not scores or (len(scores) > 1 and scores[0][0] == scores[1][0]):
        raise ValueError('Missing or ambiguous job chain alignment')
    return scores[0]


def join(jobs, batches):
    # B lines contain the vertex/compute and fragment chain addresses in
    # queue order. J lines contain only the low 32 bits of the shifted address.
    queued = [j for j in jobs if j['jc']]
    chains = [(key, b) for b in batches for key in b['keys']]
    count, i, start = alignment([r['jc'] for r in queued], [key for key, _ in chains])
    latest = {key: b['site'] for key, b in chains}
    changed = 0
    for job, (key, batch) in zip(queued[i:i+count], chains[start:start+count]):
        job['site'] = batch['site']
        batch['jobs'].append(job)
        changed += job['site'] != latest[key]
    return dict(matched=count, unmatched_queued=len(queued)-count,
                unmatched_batch_keys=len(chains)-count, different_from_last_site=changed)


def read(trace, elf):
    with open(trace) as src:
        jobs = read_jobs(src)
    maps, batches = [], []
    with open(str(trace) + '.stk', errors='replace') as src:
        for line in src:
            if line.startswith('M '):
                row = line[2:].split(None, 5)
                if len(row) == 6 and row[5].strip().endswith('libyuzu-android.so') and 'x' in row[1]:
                    low, high = (int(x, 16) for x in row[0].split('-'))
                    maps.append((low, high, int(row[2], 16)))
            elif line.startswith('B '):
                v, f, *stack = (int(x, 16) for x in line.split()[1:])
                keys = [x & 0xffffffff for x in (v, f) if x & 0xffffffff]
                batches.append(dict(keys=keys, stack=stack, jobs=[]))
    if not maps:
        raise ValueError('Missing executable mapping for libyuzu-android.so')
    result = subprocess.run(['llvm-readelf', '-lW', elf], capture_output=True, text=True, check=True)
    loads = [(int(r[1], 16), int(r[2], 16), int(r[4], 16))
             for r in map(str.split, result.stdout.splitlines()) if r and r[0] == 'LOAD']

    def address(pc):
        for low, high, off in maps:
            if low <= pc < high:
                offset = pc - low + off
                for pos, base, size in loads:
                    if pos <= offset < pos + size:
                        return base + offset - pos

    for batch in batches:
        pcs = (address(pc - 4) for pc in batch.pop('stack'))
        batch['site'] = next((pc for pc in pcs if pc), None)
    counts = join(jobs, batches)
    return [job for job in jobs if 'ready' in job], batches, counts
