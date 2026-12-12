#!/usr/bin/env python3
"""menu_row.py <x> <y1> <y2> ... : which menu row is highlighted? Reads a raw `adb exec-out screencap` (no -p) from
stdin and prints the index of the row whose pixels around (x, y) (coordinates in the 800-wide screenshot scale used
by shot.sh) are the most saturated yellow (MK8D's cursor). Prints -1 if no row looks highlighted: the best score
must pass MIN (env, default 70) and beat the runner-up by 40 (MK8D's title fireworks reached 60 on one row)."""
import os, struct, sys

d = sys.stdin.buffer.read()
w, h, fmt = struct.unpack('<III', d[:12])
hdr = 16 if (len(d) - 16) == w * h * 4 else 12
px = d[hdr:]
sc = w / 800.0
x = float(sys.argv[1])
rows = [float(v) for v in sys.argv[2:]]


def yellow(xx, yy):
    s = 0
    n = 0
    for dx in range(-30, 31, 6):
        for dy in range(-6, 7, 3):
            X, Y = int((xx + dx) * sc), int((yy + dy) * sc)
            if 0 <= X < w and 0 <= Y < h:
                i = (Y * w + X) * 4
                r, g, b = px[i], px[i + 1], px[i + 2]
                s += (min(r, g) - b)
                n += 1
    return s / max(n, 1)


scores = [yellow(x, y) for y in rows]
best = max(range(len(rows)), key=lambda i: scores[i])
second = max([s for i, s in enumerate(scores) if i != best], default=-999)
ok = scores[best] > float(os.environ.get('MIN', 70)) and scores[best] - second >= 40
print(best if ok else -1)
print(' '.join(f'{s:.0f}' for s in scores), file=sys.stderr)
