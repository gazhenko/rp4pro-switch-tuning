#!/usr/bin/env python3
"""Analyze a PanVK atom trace (debug.mesa.panvk.rp4.atrace): analyze.py <panvk-atrace.txt> [frag|vtc|cmp]
The optional slot (default frag) selects whose dependency waits are broken down by chain.
Lines: t_ns kind atom core_req d0 t0 d1 t1 js. Q = queued, F = queued atoms sent (atom field = count), C = completion read.
Reconstructs per-atom submit/ready/complete times and reports where job-slot idle time goes."""
import sys, collections
ev = []
for l in open(sys.argv[1]):
    p = l.split()
    ev.append((int(p[0]), p[1], int(p[2]), int(p[3], 16), int(p[4]), int(p[5]), int(p[6]), int(p[7]), int(p[8])))
t0 = ev[0][0]
live = {}          # atom number -> record
atoms = []
pending_q = []     # queued, not flushed
for t, k, a, cr, d0, ty0, d1, ty1, js in ev:
    if k == 'Q':
        r = dict(n=a, cr=cr, js=js, q=t, f=None, c=None, deps=[d for d, ty in ((d0, ty0), (d1, ty1)) if d and ty], dep_recs=[])
        r['dep_recs'] = [live.get(d) for d in r['deps']]
        live[a] = r; atoms.append(r); pending_q.append(r)
    elif k == 'F':
        for r in pending_q: r['f'] = t
        pending_q = []
    elif k == 'C':
        r = live.get(a)
        if r and r['c'] is None: r['c'] = t
atoms = [r for r in atoms if r['f'] and r['c']]
def kind(cr, js=-1):
    if js == 2 or (cr & (1 << 17)): return 'cmp'
    if cr & 1: return 'frag'
    if cr & 4: return 'vtc'
    if cr & 2: return 'cmp'
    return 'dep'
for r in atoms:
    r['k'] = kind(r['cr'], r['js'])
    dc = [d['c'] for d in r['dep_recs'] if d and d['c'] is not None]
    r['ready'] = max([r['f']] + dc)
span = (atoms[-1]['c'] - atoms[0]['q']) / 1e6
print(f"atoms {len(atoms)} over {span:.0f} ms; per kind:", dict(collections.Counter(r['k'] for r in atoms)))
# per slot: serialize by completion order; start = max(ready, prev completion)
for kname in ('frag', 'vtc', 'cmp'):
    L = sorted([r for r in atoms if r['k'] == kname], key=lambda r: r['c'])
    if not L: continue
    busy = 0; idle_starved = 0; idle_wait = 0; prev = L[0]['ready']
    lat = []
    for r in L:
        st = max(r['ready'], prev)
        gap_starve = max(0, min(r['f'], st) - prev)          # nothing sent yet for this slot
        gap_dep = max(0, st - max(prev, r['f']))              # sent, waiting on other atoms
        idle_starved += gap_starve; idle_wait += gap_dep
        busy += r['c'] - st
        lat.append((r['c'] - st) / 1e3)
        prev = r['c']
    lat.sort()
    tot = (L[-1]['c'] - L[0]['ready']) / 1e6
    print(f"{kname:5s} n={len(L):6d} ({len(L)/span*1000/60:.1f}/frame@60)  window {tot:.0f} ms: ready->complete {busy/1e6:.0f} ms, "
          f"waiting for CPU submit {idle_starved/1e6:.0f} ms, waiting for deps {idle_wait/1e6:.0f} ms; "
          f"per-atom ready->complete us p10 {lat[len(lat)//10]:.0f} p50 {lat[len(lat)//2]:.0f} p90 {lat[len(lat)*9//10]:.0f}")
# small fragment atoms: distribution of ready->complete

# Attribute fragment-slot dependency waits to the critical (last-completing) dependency, two levels deep.
SLOT = sys.argv[2] if len(sys.argv) > 2 else 'frag'
NAME = {'frag': 'fragment', 'vtc': 'vertex/tiler', 'cmp': 'compute'}[SLOT]
L = sorted([r for r in atoms if r['k'] == SLOT], key=lambda r: r['c'])
attr = collections.Counter(); prev = L[0]['ready']
def crit(r):
    ds = [d for d in r['dep_recs'] if d and d['c'] is not None]
    return max(ds, key=lambda d: d['c']) if ds else None
def chain(r, depth=6):
    out = []
    while r is not None and depth:
        c = crit(r)
        if c is None or c['c'] <= r['f']: out.append('cpu'); break
        out.append(c['k']); r = c; depth -= 1
    return '<-'.join(out)
for r in L:
    st = max(r['ready'], prev)
    g = max(0, st - max(prev, r['f']))
    if g > 0: attr[chain(r)] += g
    prev = r['c']
print(f"{NAME}-slot dep waits by critical chain (ms):")
for k, v in attr.most_common(12): print(f"  {v/1e6:7.1f}  {k}")
# Per-occurrence size of fragment-slot dependency gaps, by first two links of the chain.
occ = collections.defaultdict(list); prev = L[0]['ready']
for r in L:
    st = max(r['ready'], prev)
    g = max(0, st - max(prev, r['f']))
    if g > 0: occ['<-'.join(chain(r).split('<-')[:3])].append(g / 1e3)
    prev = r['c']
print("gap occurrences (first 3 links): count/frame@50, mean us, p50, p90")
for k, v in sorted(occ.items(), key=lambda kv: -sum(kv[1]))[:8]:
    v.sort(); print(f"  {k:22s} {len(v)/span*20:6.1f} {sum(v)/len(v):7.0f} {v[len(v)//2]:7.0f} {v[len(v)*9//10]:7.0f}")
