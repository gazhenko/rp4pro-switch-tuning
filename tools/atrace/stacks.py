#!/usr/bin/env python3
"""stacks.py <panvk-atrace.txt> <unstripped libyuzu-android.so> [top N]
Joins an atom trace (PanVK 5y+, debug.mesa.panvk.rp4.atrace) with its <out>.stk file (each submitted batch's
job-chain addresses + the call stack that opened it) and attributes the fragment slot's dependency waits to the
Eden call sites of the compute/vertex atoms on the critical chain. Needs llvm-readelf / llvm-symbolizer on PATH."""
import sys, os, subprocess, collections

trace, elf = sys.argv[1], sys.argv[2]
top = int(sys.argv[3]) if len(sys.argv) > 3 else 20

# --- atoms (same reconstruction as analyze.py) ---
live, atoms, pending = {}, [], []
for l in open(trace):
    p = l.split()
    t, k, a, cr = int(p[0]), p[1], int(p[2]), int(p[3], 16)
    d0, ty0, d1, ty1, js = (int(x) for x in p[4:9])
    if k == 'Q':
        r = dict(n=a, cr=cr, js=js, q=t, f=None, c=None, jc=0,
                 dep_recs=[live.get(d) for d, ty in ((d0, ty0), (d1, ty1)) if d and ty])
        live[a] = r; atoms.append(r); pending.append(r)
    elif k == 'J':
        if a in live: live[a]['jc'] = cr
    elif k == 'F':
        for r in pending: r['f'] = t
        pending = []
    elif k == 'C':
        r = live.get(a)
        if r and r['c'] is None: r['c'] = t
atoms = [r for r in atoms if r['f'] and r['c']]
def kind(cr, js):
    if js == 2 or (cr & (1 << 17)): return 'cmp'
    if cr & 1: return 'frag'
    if cr & 4: return 'vtc'
    if cr & 2: return 'cmp'
    return 'dep'
for r in atoms:
    r['k'] = kind(r['cr'], r['js'])
    dc = [d['c'] for d in r['dep_recs'] if d and d['c'] is not None]
    r['ready'] = max([r['f']] + dc)

# --- batch stacks ---
maps, jc2stk = [], {}
for l in open(trace + '.stk', errors='replace'):
    if l.startswith('M '):
        f = l[2:].split(None, 5)
        if len(f) > 5 and f[5].strip().endswith('libyuzu-android.so') and 'x' in f[1]:
            lo, hi = (int(x, 16) for x in f[0].split('-'))
            maps.append((lo, hi, int(f[2], 16)))
    elif l.startswith('B '):
        f = l.split()
        v, fr, stk = int(f[1], 16) & 0xffffffff, int(f[2], 16) & 0xffffffff, [int(x, 16) for x in f[3:]]
        if v: jc2stk[v] = stk
        if fr: jc2stk[fr] = stk
out = subprocess.run(['llvm-readelf', '-lW', elf], capture_output=True, text=True).stdout
LOADS = [(int(p[1], 16), int(p[2], 16), int(p[4], 16)) for p in (q.split() for q in out.splitlines()) if p and p[0] == 'LOAD']
def va(a):
    for lo, hi, off in maps:
        if lo <= a < hi:
            o = a - lo + off
            for po, pv, fs in LOADS:
                if po <= o < po + fs: return pv + o - po
def site(stk):
    v = [va(a - 4) for a in stk]
    v = [x for x in v if x]
    return v[0] if v else None

# --- fragment-slot dependency gaps, attributed to the first non-join atom on the critical chain ---
def crit(r):
    ds = [d for d in r['dep_recs'] if d and d['c'] is not None]
    return max(ds, key=lambda d: d['c']) if ds else None
L = sorted([r for r in atoms if r['k'] == 'frag'], key=lambda r: r['c'])
gap_by = collections.Counter(); n_by = collections.Counter(); prev = L[0]['ready']
for r in L:
    st = max(r['ready'], prev)
    g = max(0, st - max(prev, r['f']))
    if g > 0:
        # walk: frag <- vtc (same batch) <- ... first atom of another batch that held it
        c, path = crit(r), []
        while c is not None and len(path) < 6:
            path.append(c)
            if c['k'] in ('cmp',) or (c['k'] == 'vtc' and path[0] is not c): break
            c = crit(c)
        blame = next((x for x in path if x['k'] == 'cmp'), None) or (path[-1] if path else None)
        key = (blame['k'] if blame else 'cpu', site(jc2stk.get(blame['jc'], [])) if blame else None)
        gap_by[key] += g; n_by[key] += 1
    prev = r['c']
addrs = sorted({k[1] for k in gap_by if k[1]})
names = {}
if addrs:
    o = subprocess.run(['llvm-symbolizer', '--obj=' + elf, '--inlines', '--demangle', '--output-style=LLVM'],
                       input='\n'.join('0x%x' % a for a in addrs), capture_output=True, text=True).stdout
    for a, b in zip(addrs, o.strip().split('\n\n')):
        ls = b.split('\n')
        fr = [ls[i].split('(')[0][:60] + ' @' + ls[i + 1].split('/')[-1] for i in range(0, len(ls) - 1, 2)]
        names[a] = ' <- '.join(fr[:3])
span = (atoms[-1]['c'] - atoms[0]['q']) / 1e9
print(f"fragment-slot dependency waits by blamed atom kind + Eden call site ({span:.1f} s):")
for (k, a), v in gap_by.most_common(top):
    print(f"  {v/1e6:7.1f} ms  n={n_by[(k, a)]:5d}  {k:4s} {names.get(a, '(no stack)' if a is None else hex(a))}")

# --- RP4_BUSY=1: GPU busy time per job slot, by the Eden call site that opened each atom's batch ---
if os.environ.get('RP4_BUSY'):
    busy = collections.Counter(); nb = collections.Counter()
    for k in ('cmp', 'frag', 'vtc'):
        prev = 0
        for r in sorted((x for x in atoms if x['k'] == k), key=lambda x: x['c']):
            st = max(r['ready'], prev)
            d = max(0, r['c'] - st)
            key = (k, site(jc2stk.get(r['jc'], [])))
            busy[key] += d; nb[key] += 1
            prev = r['c']
    baddrs = sorted({a for _, a in busy if a and a not in names})
    if baddrs:
        o = subprocess.run(['llvm-symbolizer', '--obj=' + elf, '--inlines', '--demangle', '--output-style=LLVM'],
                           input='\n'.join('0x%x' % a for a in baddrs), capture_output=True, text=True).stdout
        for a, b in zip(baddrs, o.strip().split('\n\n')):
            ls = b.split('\n')
            fr = [ls[i].split('(')[0][:60] + ' @' + ls[i + 1].split('/')[-1] for i in range(0, len(ls) - 1, 2)]
            names[a] = ' <- '.join(fr[:3])
    print(f"\nGPU busy time per slot by Eden call site ({span:.1f} s):")
    for (k, a), v in busy.most_common(top):
        print(f"  {v/1e6:7.1f} ms  n={nb[(k, a)]:5d}  {k:4s} {names.get(a, '(no stack)' if a is None else hex(a))}")
