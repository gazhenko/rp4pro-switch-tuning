#!/usr/bin/env python3
"""cubedump.py <file.bin>... : summarise Eden RP4 `debug.eden.dumpcube` dumps (raw, all levels and layers, layer-major
per level, Eden's unswizzled layout). Prints, per level and layer, the mean and max of R, G, B, A.
Formats (Eden PixelFormat): 16 RGBA16F, 21 B10G11R11F, 22 RGBA32UI (as 4 u32 words; BC3 blocks in disguise are
decoded too), 25/66 BC3 (decoded; for MK8D's RGBM cube also prints mean rgb*a)."""
import re, struct, sys

def h2f(v):
    return struct.unpack('<e', struct.pack('<H', v))[0]

def f11(v):
    e, m = v >> 6, v & 63
    return 0.0 if e == 0 and m == 0 else (m / 64) * 2 ** -14 if e == 0 else float('inf') if e == 31 else (1 + m / 64) * 2.0 ** (e - 15)

def f10(v):
    e, m = v >> 5, v & 31
    return 0.0 if e == 0 and m == 0 else (m / 32) * 2 ** -14 if e == 0 else float('inf') if e == 31 else (1 + m / 32) * 2.0 ** (e - 15)

def bc3_block(b):
    """16 texels (r, g, b, a) in 0..1 from one 16-byte BC3 block."""
    a0, a1 = b[0], b[1]
    ai = int.from_bytes(b[2:8], 'little')
    al = [a0, a1] + ([((6 - i) * a0 + (1 + i) * a1) / 7 for i in range(6)] if a0 > a1 else
                     [((4 - i) * a0 + (1 + i) * a1) / 5 for i in range(4)] + [0, 255])
    c0, c1 = struct.unpack('<HH', b[8:12])
    def rgb(c): return ((c >> 11) * 255 / 31, ((c >> 5) & 63) * 255 / 63, (c & 31) * 255 / 31)
    p0, p1 = rgb(c0), rgb(c1)
    cl = [p0, p1, tuple((2 * x + y) / 3 for x, y in zip(p0, p1)), tuple((x + 2 * y) / 3 for x, y in zip(p0, p1))]
    ci = struct.unpack('<I', b[12:16])[0]
    out = []
    for t in range(16):
        c = cl[(ci >> (2 * t)) & 3]
        a = al[(ai >> (3 * t)) & 7]
        out.append((c[0] / 255, c[1] / 255, c[2] / 255, a / 255))
    return out

def texels(fmt, data):
    if fmt == 16:
        for i in range(0, len(data) - 7, 8):
            yield tuple(h2f(x) for x in struct.unpack('<4H', data[i:i + 8]))
    elif fmt == 21:
        for i in range(0, len(data) - 3, 4):
            v = struct.unpack('<I', data[i:i + 4])[0]
            yield (f11(v & 2047), f11((v >> 11) & 2047), f10(v >> 22), 1.0)
    elif fmt in (25, 66, 22):
        for i in range(0, len(data) - 15, 16):
            yield from bc3_block(data[i:i + 16])

def summary(px):
    px = [p for p in px if all(x == x and abs(x) != float('inf') for x in p)]
    if not px:
        return 'no finite texels'
    n = len(px)
    mean = [sum(p[c] for p in px) / n for c in range(4)]
    mx = [max(p[c] for p in px) for c in range(4)]
    rgbm = sum((p[0] + p[1] + p[2]) / 3 * p[3] for p in px) / n
    return (f"mean {mean[0]:.4g} {mean[1]:.4g} {mean[2]:.4g} a {mean[3]:.4g} | max {mx[0]:.4g} {mx[1]:.4g} {mx[2]:.4g} "
            f"a {mx[3]:.4g} | mean rgb*a {rgbm:.4g}")

BPB = {16: 8, 21: 4, 22: 16, 25: 16, 66: 16}
BLOCK = {25: 4, 66: 4}
for path in sys.argv[1:]:
    m = re.search(r'-f(\d+)-(\d+)x(\d+)-L(\d+)-A(\d+)\.bin$', path)
    if not m:
        continue
    fmt, w, h, levels, layers = map(int, m.groups())
    if fmt not in BPB:
        print(path.rsplit('/', 1)[-1], 'format', fmt, 'skipped')
        continue
    d = open(path, 'rb').read()
    print(path.rsplit('/', 1)[-1], len(d), 'bytes')
    off = 0
    bs = BLOCK.get(fmt, 1)
    for lv in range(levels):
        lw, lh = max(1, w >> lv), max(1, h >> lv)
        per_layer = ((lw + bs - 1) // bs) * ((lh + bs - 1) // bs) * BPB[fmt]
        for ly in range(layers):
            chunk = d[off + ly * per_layer: off + (ly + 1) * per_layer]
            if ly < int(__import__("os").environ.get("LAYERS", "9999")):
                print(f"  L{lv} {lw}x{lh} layer {ly}: {summary(list(texels(fmt, chunk)))}")
        off += per_layer * layers
