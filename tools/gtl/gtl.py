#!/usr/bin/env python3
"""gtl.py <prefix> [--from MS] [--len MS] [--threads N] [--mhz 836]
Decodes tools/gtl captures (<prefix>.bin + <prefix>.sf.txt). Prints a per-thread CPU summary, then an ASCII
timeline: one row per sample with GPU busy (GPU_ACTIVE / cycles in the interval), job-slot 0/1 busy, the top threads'
on-CPU fraction, and a '|' where SurfaceFlinger presented an Eden frame."""
import struct, sys
from pathlib import Path

def load_samples(path):
    """Read the counters without requiring a matching SurfaceFlinger text file."""
    d = Path(path).read_bytes()
    if len(d) < 8 or d[:4] != b'GTL1':
        raise ValueError('Invalid GTL1 header')
    n = struct.unpack_from('<I', d, 4)[0]; off = 8; th = []
    if n > 512 or len(d) < off + 20 * n:
        raise ValueError('Invalid GTL1 thread table')
    for _ in range(n):
        tid = struct.unpack_from('<i', d, off)[0]; comm = d[off + 4:off + 20].split(b'\0')[0].decode(errors='replace')
        th.append((tid, comm)); off += 20
    rs = 8 + 16 + 8 * n; recs = []
    if (len(d) - off) % rs:
        raise ValueError('Partial GTL1 sample')
    while off + rs <= len(d):
        t, g, j0, j1, j2 = struct.unpack_from('<Q4I', d, off)
        cpu = struct.unpack_from('<%dQ' % n, d, off + 24); recs.append((t, g, j0, j1, j2, cpu)); off += rs
    return th, recs

def load(prefix):
    th, recs = load_samples(prefix + '.bin')
    pres = []
    for l in Path(prefix + '.sf.txt').read_text().splitlines():
        f = l.split()
        if len(f) == 3 and int(f[1]) not in (0, 9223372036854775807): pres.append(int(f[1]))
    return th, recs, pres

def main():
    a = sys.argv[1:]; prefix = a[0]
    opt = lambda k, dv: float(a[a.index(k) + 1]) if k in a else dv
    th, recs, pres = load(prefix); mhz = opt('--mhz', 836); N = int(opt('--threads', 8))
    t0, t1 = recs[0][0], recs[-1][0]; dur = (t1 - t0) / 1e9
    pres = [p for p in pres if t0 <= p <= t1]
    tot = [(recs[-1][5][i] - recs[0][5][i]) / 1e9 / dur for i in range(len(th))]
    order = sorted(range(len(th)), key=lambda i: -tot[i])
    gsum = sum(r[1] for r in recs[1:]); print('samples %d over %.2f s (%.2f ms avg), GPU busy %.0f %%, frames presented %d (%.1f fps)' % (
        len(recs), dur, dur * 1e3 / len(recs), 100 * gsum / (dur * mhz * 1e6), len(pres), (len(pres) - 1) / ((pres[-1] - pres[0]) / 1e9) if len(pres) > 1 else 0))
    for i in order[:14]: print('  %5.1f %%  %-16s tid %d' % (100 * tot[i], th[i][1], th[i][0]))
    if len(pres) > 1:
        ft = [(b - a_) / 1e6 for a_, b in zip(pres, pres[1:])]
        print('frame times ms:', ' '.join('%.0f' % x for x in ft))
    top = order[:N]
    print('\n ms     GPU  js0 js1 | ' + ' '.join('%-6.6s' % th[i][1] for i in top))
    start = opt('--from', 0); length = opt('--len', 200); pi = 0
    for k in range(1, len(recs)):
        tm = (recs[k][0] - t0) / 1e6
        if tm < start or tm > start + length: continue
        dt = (recs[k][0] - recs[k - 1][0]); cyc = dt / 1e9 * mhz * 1e6
        mark = ''
        while pi < len(pres) and pres[pi] <= recs[k][0]:
            if pres[pi] > recs[k - 1][0]: mark = ' |frame'
            pi += 1
        bar = lambda x: ' .:-=+*#%@'[min(9, int(x * 10))]
        cells = []
        for i in top:
            f = (recs[k][5][i] - recs[k - 1][5][i]) / dt; cells.append('  %s   ' % bar(f))
        print('%6.1f  %3.0f%% %3.0f %3.0f | %s%s' % (tm, 100 * recs[k][1] / cyc, 100 * recs[k][2] / cyc, 100 * recs[k][3] / cyc, ' '.join(cells), mark))

if __name__ == '__main__':
    main()
