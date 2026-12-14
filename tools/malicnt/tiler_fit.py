#!/usr/bin/env python3
"""tiler_fit.py [--group NAME=prefix[,prefix...]]... <capture.bin>...
How the tiler's active time splits between triangles and jobs across malicnt captures.

Fits TILER_ACTIVE = a * TRIANGLES + b * JS1_JOBS (no constant term) by least squares over
the counter samples of every capture, and prints each capture's own ratios. Idle samples
are left out. A group fits only the captures whose file name starts with one of its
prefixes; a prefix written as !text selects names that do not contain text.

The fit says how the counters move together. It does not say what the hardware spends the
per-job part on, and fits of a single title are unstable because its triangles and jobs
rise and fall together.
"""
import argparse
import os
import runpy
from pathlib import Path

decode = runpy.run_path(str(Path(__file__).with_name('decode.py')))
FE, TILER = decode['FE'], decode['TILER']
MIN_TILER, MIN_TRIANGLES = 1_000_000, 1_000


def lstsq(rows, y):
    """Least squares without a constant term, by Gauss-Jordan on the normal equations."""
    n = len(rows[0])
    m = [[sum(r[i] * r[j] for r in rows) for j in range(n)] +
         [sum(r[i] * v for r, v in zip(rows, y))] for i in range(n)]
    for i in range(n):
        pivot = max(range(i, n), key=lambda k: abs(m[k][i]))
        m[i], m[pivot] = m[pivot], m[i]
        if abs(m[i][i]) < 1e-9 * max(1.0, max(abs(v) for v in m[i][:n])):
            raise ValueError('The columns are not independent')
        for k in range(n):
            if k != i:
                f = m[k][i] / m[i][i]
                m[k] = [a - f * b for a, b in zip(m[k], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


def samples(recs):
    """Busy counter samples of one capture as dicts."""
    out = []
    for _, blocks in recs:
        if len(blocks) < 2:
            raise ValueError('Capture has no tiler block')
        fe, ti = blocks[0], blocks[1]
        row = dict(tiler=ti[TILER['TILER_ACTIVE']], tris=ti[TILER['TRIANGLES']],
                   jobs=fe[FE['JS1_JOBS']], js1=fe[FE['JS1_ACTIVE']], gpu=fe[FE['GPU_ACTIVE']])
        if row['tiler'] > MIN_TILER and row['tris'] > MIN_TRIANGLES and row['jobs']:
            out.append(row)
    return out


def fit(rows):
    """(cycles per triangle, cycles per job, R squared) for a list of samples."""
    y = [float(r['tiler']) for r in rows]
    x = [[float(r['tris']), float(r['jobs'])] for r in rows]
    a, b = lstsq(x, y)
    mean = sum(y) / len(y)
    spread = sum((v - mean) ** 2 for v in y)
    left = sum((v - a * r[0] - b * r[1]) ** 2 for v, r in zip(y, x))
    return a, b, (1 - left / spread if spread else 0.0)


def ratios(rows):
    total = {k: sum(r[k] for r in rows) for k in rows[0]}
    return dict(samples=len(rows), per_triangle=total['tiler'] / total['tris'],
                per_job=total['tiler'] / total['jobs'],
                triangles_per_job=total['tris'] / total['jobs'],
                tiler_share_of_slot1=total['tiler'] / total['js1'] if total['js1'] else 0.0)


def selects(prefixes, name):
    wanted = tuple(p for p in prefixes if not p.startswith('!'))
    barred = [p[1:] for p in prefixes if p.startswith('!')]
    return (not wanted or name.startswith(wanted)) and not any(t in name for t in barred)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--group', action='append', default=[])
    parser.add_argument('captures', nargs='+')
    args = parser.parse_args()
    per_file = {}
    for path in args.captures:
        rows = samples(decode['load'](path))
        if len(rows) >= 3:
            per_file[os.path.basename(path)] = rows
    everything = [r for rows in per_file.values() for r in rows]
    print(f"captures with busy samples: {len(per_file)} of {len(args.captures)}, "
          f"samples {len(everything)}")
    print(f"{'capture':36s} {'samples':>7s} {'cycles/triangle':>15s} {'cycles/job':>10s} "
          f"{'triangles/job':>13s} {'tiler/slot 1':>12s}")
    for name, rows in sorted(per_file.items()):
        r = ratios(rows)
        print(f"{name[:36]:36s} {r['samples']:7d} {r['per_triangle']:15.2f} {r['per_job']:10.0f} "
              f"{r['triangles_per_job']:13.1f} {r['tiler_share_of_slot1']:12.2f}")
    print(f"{'fit':36s} {'samples':>7s} {'cycles/triangle':>15s} {'cycles/job':>10s} {'R2':>6s}")
    groups = [('all captures', [])] + [(g.split('=', 1)[0], g.split('=', 1)[1].split(','))
                                       for g in args.group]
    for label, prefixes in groups:
        rows = [r for name, f in per_file.items() if selects(prefixes, name) for r in f]
        if len(rows) < 10:
            print(f"{label[:36]:36s} {len(rows):7d} too few samples")
            continue
        a, b, r2 = fit(rows)
        print(f"{label[:36]:36s} {len(rows):7d} {a:15.2f} {b:10.0f} {r2:6.3f}")


if __name__ == '__main__':
    main()
