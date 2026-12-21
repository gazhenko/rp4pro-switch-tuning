#!/usr/bin/env python3
"""cup_grid.py [file.png] : on MK8D's cup grid, which of the 12 cups (0-5 top row, 6-11 bottom row) has the
yellow corner cursor? Prints the index, -2 when the grid shows but the cursor is not clear, or -1 when the screen
is not the cup grid. Reads a PNG path, or a raw
`adb exec-out screencap` from stdin.

The grid is recognised by the gold rims of the cup medals at their fixed places (at least 10 of 12; the selected
medal is drawn larger and lighter). The kart-parts screen also has a yellow selection frame, so the cursor
alone is not enough: a new-part notice there once took a scripted press and sent a soak back into the same cup."""
import math, struct, subprocess, sys


def frame():
    if len(sys.argv) > 1:
        raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', sys.argv[1], '-vf', 'scale=800:449', '-f',
                              'rawvideo', '-pix_fmt', 'rgba', '-'], capture_output=True, check=True).stdout
        return raw, 800, 449, 0
    d = sys.stdin.buffer.read()
    w, h, _ = struct.unpack('<III', d[:12])
    return d, w, h, len(d) - 4 * w * h


d, w, h, off = frame()
sx, sy = w / 800.0, h / 449.0


def px(x, y):
    X, Y = int(x * sx), int(y * sy)
    if not (0 <= X < w and 0 <= Y < h):
        return 0, 0, 0
    i = off + (Y * w + X) * 4
    return d[i], d[i + 1], d[i + 2]


def gold(r, g, b):
    return r > 160 and g > 120 and b < 90 and r >= g


def yellow(x0, y0, size=16):
    n = 0
    for y in range(y0, y0 + size, 2):
        for x in range(x0, x0 + size, 2):
            r, g, b = px(x, y)
            n += r > 200 and g > 170 and b < 100
    return n


CENTERS = [(88 + 125 * col, cy) for cy in (72, 183) for col in range(6)]
CURSOR = [(85 + 125 * col, cy) for cy in (75, 185) for col in range(6)]  # corner brackets, cup_pos.py's frame
rims = []
for cx, cy in CENTERS:
    best = 0
    for radius in (40, 43, 46):
        best = max(best, sum(gold(*px(cx + radius * math.cos(a), cy + radius * math.sin(a)))
                             for a in (2 * math.pi * k / 24 for k in range(24))))
    rims.append(best)
medals = sum(r >= 12 for r in rims)
scores = [sum(yellow(cx + dx, cy + dy) for dx, dy in ((-55, -55), (39, -55), (-55, 40), (39, 40)))
          for cx, cy in CURSOR]
best = max(range(12), key=lambda i: scores[i])
second = max(s for i, s in enumerate(scores) if i != best)
grid = medals >= 10
# -2: the grid is on screen but the cursor is not clear yet (the selected medal pulses). The caller reads again
# instead of pressing A, which would start whichever cup the cursor is on.
sure = scores[best] >= 8 and scores[best] >= 2 * max(second, 1)
print(best if grid and sure else -2 if grid else -1)
print('medals', medals, 'rims', ' '.join(map(str, rims)), 'cursor', ' '.join(map(str, scores)), file=sys.stderr)
