#!/usr/bin/env python3
"""perframe.py <prefix> [--mhz 836]: per presented-frame interval, GPU busy ms and top threads' on-CPU ms;
averages grouped by interval length (~16.7 vs ~33.3 ms), plus GPU idle-gap histogram."""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gtl import load
prefix = sys.argv[1]; mhz = 836
th, recs, pres = load(prefix)
t0, t1 = recs[0][0], recs[-1][0]; pres = [p for p in pres if t0 <= p <= t1]
names = ['GPU', 'CPUCore_0', 'CPUCore_1', 'CPUCore_2', 'CPUCore_3', 'mali-cmar-backe', 'VulkanWorker', 'VulkanPresent']
idx = {n: [i for i, t in enumerate(th) if t[1] == n] for n in names}
def window(a, b):
    g = 0.0; c = collections.Counter()
    for k in range(1, len(recs)):
        lo, hi = recs[k - 1][0], recs[k][0]
        ov = max(0, min(hi, b) - max(lo, a))
        if not ov: continue
        frac = ov / (hi - lo); g += recs[k][1] * frac / (mhz * 1e3)
        for n, ii in idx.items():
            for i in ii: c[n] += (recs[k][5][i] - recs[k - 1][5][i]) * frac / 1e6
    return g, c
groups = collections.defaultdict(list)
for a, b in zip(pres, pres[1:]):
    ft = (b - a) / 1e6; key = 17 if ft < 25 else 33 if ft < 42 else 50
    groups[key].append(window(a, b))
print('%-5s %4s %8s ' % ('frame', 'n', 'GPU ms') + ' '.join('%9.9s' % n for n in names))
for key in sorted(groups):
    L = groups[key]; n = len(L)
    print('%-5s %4d %8.1f ' % (key, n, sum(g for g, _ in L) / n) + ' '.join('%9.1f' % (sum(c[x] for _, c in L) / n) for x in names))
# GPU idle gaps (samples with GPU busy < 5 %)
gaps = []; run = 0
for k in range(1, len(recs)):
    dt = recs[k][0] - recs[k - 1][0]; busy = recs[k][1] / (dt / 1e9 * mhz * 1e6)
    if busy < 0.05: run += dt / 1e6
    elif run: gaps.append(run); run = 0
h = collections.Counter(min(int(g), 10) for g in gaps)
print('GPU idle gaps (ms bucket: count, total ms):', ', '.join('%d%s: %d' % (b, '+' if b == 10 else '', h[b]) for b in sorted(h)), ' total idle %.0f ms of %.0f' % (sum(gaps), (t1 - t0) / 1e6))
dts = sorted((recs[k][0] - recs[k - 1][0]) / 1e6 for k in range(1, len(recs)))
print('sample interval ms p50 %.2f p99 %.2f max %.2f' % (dts[len(dts) // 2], dts[int(len(dts) * .99)], dts[-1]))
