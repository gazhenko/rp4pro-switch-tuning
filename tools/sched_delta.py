"""Diff two diag-sched.sh snapshots: per-thread run time, run-queue wait and wakeups; idle-state entries per core."""
import sys, collections

def load(p):
    t = None; th = {}; idle = {}
    for l in open(p, errors='replace'):
        f = l.split()
        if not f: continue
        if f[0] == 'T': t = float(f[1])
        elif f[0] in 'KE' and len(f) >= 7:
            try: th[(f[0], f[1])] = (int(f[2]), int(f[3]), int(f[4]), f[5], ' '.join(f[6:]))
            except ValueError: pass
        elif f[0] == 'F':
            idle[('F', f[1])] = {int(a): int(b) for a, b in zip(f[2::2], f[3::2])}
        elif f[0] == 'I' and len(f) == 5:
            idle[(int(f[1]), f[2])] = (int(f[3]), int(f[4]))
    return t, th, idle

t0, a, i0 = load(sys.argv[1]); t1, b, i1 = load(sys.argv[2])
dt = t1 - t0
print(f'window {dt:.2f} s')
rows = []
for k, v in b.items():
    if k not in a: continue
    u = a[k]
    run = (v[0]-u[0])/1e6; wait = (v[1]-u[1])/1e6; n = v[2]-u[2]
    if n <= 0: continue
    rows.append((run, wait, n, k[0], v[4]))
rows.sort(reverse=True)
print('%-4s %-34s %8s %8s %9s %9s %9s' % ('kind', 'thread', 'run%', 'wait%', 'slices/s', 'run us', 'wait us'))
for run, wait, n, kind, name in rows[:22]:
    print('%-4s %-34s %8.1f %8.1f %9.0f %9.1f %9.1f' % (kind, name[:34], run/dt/10, wait/dt/10, n/dt, run*1000/n, wait*1000/n))
agg = collections.defaultdict(lambda: [0, 0, 0])
for run, wait, n, kind, name in rows:
    if kind == 'K' and '/u17' in name:
        g = agg['kworker/u17 (mali_jd pool)']; g[0] += run; g[1] += wait; g[2] += n
for name, (run, wait, n) in agg.items():
    print('%-39s %8.1f %8.1f %9.0f %9.1f %9.1f' % (name, run/dt/10, wait/dt/10, n/dt, run*1000/n, wait*1000/n))
for pol in ('0', '4', '7'):
    if ('F', pol) in i0 and ('F', pol) in i1:
        d = {k: i1[('F', pol)][k] - i0[('F', pol)].get(k, 0) for k in i1[('F', pol)]}
        tot = sum(d.values()) or 1
        mean = sum(k * v for k, v in d.items()) / tot / 1e6
        top = max(d)
        low = sum(v for k, v in d.items() if k <= top * 0.6) / tot * 100
        print('policy%s mean %.2f GHz, at top step %.1f%%, at or below 60%% of top %.1f%%' % (pol, mean, d[top] / tot * 100, low))
i0 = {k: v for k, v in i0.items() if k[0] != 'F'}; i1 = {k: v for k, v in i1.items() if k[0] != 'F'}
print('idle-state entries per second and share of time, by core')
names = ['wfi'] + sorted({k[1] for k in i1 if k[1] != 'wfi'})
for c in range(8):
    out = []
    for (cc, nm), v in sorted(i1.items()):
        if cc != c or (cc, nm) not in i0: continue
        du = v[0]-i0[(cc, nm)][0]; dtime = (v[1]-i0[(cc, nm)][1])/1e6
        out.append('%s %6.0f/s %4.1f%%' % (nm, du/dt, dtime/dt*100))
    print('cpu%d  ' % c + ' | '.join(out))
