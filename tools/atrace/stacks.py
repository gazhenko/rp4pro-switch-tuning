#!/usr/bin/env python3
"""stacks.py <panvk-atrace.txt> <unstripped libyuzu-android.so> [top N]
Joins an atom trace (PanVK 5y+, debug.mesa.panvk.rp4.atrace) with its <out>.stk file (each submitted batch's
job-chain addresses + the call stack that opened it) and attributes the fragment slot's dependency waits to the
Eden call sites of the compute/vertex atoms on the critical chain. Needs llvm-readelf / llvm-symbolizer on PATH.
RP4_SLOT=vtc attributes the vertex/tiler slot's waits instead and adds what the blamed atom itself waited for."""
import collections
import os
from pathlib import Path
import runpy
import subprocess
import sys

trace, elf = sys.argv[1], sys.argv[2]
top = int(sys.argv[3]) if len(sys.argv) > 3 else 20

atoms, _, _ = runpy.run_path(str(Path(__file__).with_name('jobs.py')))['read'](trace, elf)

# --- fragment-slot dependency gaps, attributed to the first non-join atom on the critical chain ---
def crit(r):
    ds = [d for d in r['dep_recs'] if d and d['c'] is not None]
    return max(ds, key=lambda d: d['c']) if ds else None
SLOT = os.environ.get('RP4_SLOT', 'frag')
L = sorted([r for r in atoms if r['k'] == SLOT], key=lambda r: r['c'])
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
        key = (blame['k'] if blame else 'cpu', blame['site'] if blame else None if blame else None)
        if SLOT != 'frag':
            held = crit(blame) if blame else None
            late = held is not None and held['c'] > blame['f']
            key += (held['k'] if late else 'cpu or slot',)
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
print(f"{ {'frag': 'fragment', 'vtc': 'vertex/tiler', 'cmp': 'compute'}[SLOT]}-slot dependency waits by blamed atom kind + Eden call site ({span:.1f} s):")
for key, v in gap_by.most_common(top):
    k, a = key[:2]
    after = f"  [after {key[2]}]" if len(key) > 2 else ''
    print(f"  {v/1e6:7.1f} ms  n={n_by[key]:5d}  {k:4s} {names.get(a, '(no stack)' if a is None else hex(a))}{after}")

# --- RP4_BUSY=1: GPU busy time per job slot, by the Eden call site that opened each atom's batch ---
if os.environ.get('RP4_BUSY'):
    busy = collections.Counter(); nb = collections.Counter()
    for k in ('cmp', 'frag', 'vtc'):
        prev = 0
        for r in sorted((x for x in atoms if x['k'] == k), key=lambda x: x['c']):
            st = max(r['ready'], prev)
            d = max(0, r['c'] - st)
            key = (k, r['site'])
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
