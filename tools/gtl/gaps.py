#!/usr/bin/env python3
"""gaps.py <prefix> [--mhz 836] [--min 10]: which threads run during GPU idle gaps of >= min ms vs. GPU-busy time.
Prints per-thread on-CPU fraction (of wall time) inside long gaps and outside them."""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gtl import load
a = sys.argv[1:]; prefix = a[0]
opt = lambda k, dv: float(a[a.index(k) + 1]) if k in a else dv
mhz = opt('--mhz', 836); mn = opt('--min', 10)
th, recs, pres = load(prefix)
# mark samples idle; group consecutive idle samples into gaps
idle = []
for k in range(1, len(recs)):
    dt = recs[k][0] - recs[k - 1][0]; idle.append(recs[k][1] / (dt / 1e9 * mhz * 1e6) < 0.05)
ingap = [False] * len(idle); k = 0
while k < len(idle):
    if idle[k]:
        j = k
        while j < len(idle) and idle[j]: j += 1
        if (recs[j][0] - recs[k][0]) / 1e6 >= mn:
            for m in range(k, j): ingap[m] = True
        k = j
    else: k += 1
gw = sum(recs[k + 1][0] - recs[k][0] for k in range(len(idle)) if ingap[k])
bw = sum(recs[k + 1][0] - recs[k][0] for k in range(len(idle)) if not ingap[k])
gc = collections.Counter(); bc = collections.Counter()
for k in range(len(idle)):
    for i in range(len(th)):
        d = recs[k + 1][5][i] - recs[k][5][i]
        (gc if ingap[k] else bc)[i] += d
print('long-gap wall %.0f ms, other %.0f ms' % (gw / 1e6, bw / 1e6))
order = sorted(range(len(th)), key=lambda i: -(gc[i] / max(gw, 1)))
print('%-18s %7s %7s' % ('thread', 'in-gap', 'other'))
for i in order[:int(opt('--threads', 14))]:
    print('%-18s %6.0f%% %6.0f%%' % (th[i][1], 100 * gc[i] / max(gw, 1), 100 * bc[i] / max(bw, 1)))
