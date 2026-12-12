#!/usr/bin/env python3
"""Skip Paper Mario measurements on Eden's light single-profile picker."""
import struct
import sys


def picker_visible(data):
    if len(data) < 12:
        raise ValueError('missing screencap header')
    w, h, fmt = struct.unpack_from('<III', data)
    offset = len(data) - 4 * w * h
    if fmt not in (1, 2) or offset not in (12, 16) or w < 320 or h < 180:
        raise ValueError('unsupported or incomplete screencap')

    # Work in 800 x 450 reference coordinates. Avoid the name and avatar.
    def region(left, top, right, bottom):
        for y in range(top * h // 450, bottom * h // 450):
            for x in range(left * w // 800, right * w // 800, 2):
                i = offset + (y * w + x) * 4
                yield data[i], data[i + 1], data[i + 2]

    def fraction(box, predicate):
        samples = list(region(*box))
        return sum(map(predicate, samples)) / len(samples)

    def panel(p):
        return min(p) >= 233 and max(p) <= 247 and max(p) - min(p) < 5

    # Gray lower panel, white edges of the centered user tile, text at
    # upper left and a darker rule across the bottom of the panel.
    return (fraction((35, 206, 235, 385), panel) > 0.94 and
            fraction((575, 206, 760, 385), panel) > 0.94 and
            fraction((358, 304, 377, 329), lambda p: min(p) > 249) > 0.80 and
            fraction((40, 167, 161, 188), lambda p: max(p) < 170) > 0.02 and
            fraction((60, 398, 748, 409), lambda p: max(p) < 185) > 0.025)


if __name__ == '__main__':
    try:
        visible = picker_visible(sys.stdin.buffer.read())
    except ValueError as error:
        print(f'Paper Mario capture failed ({error})', file=sys.stderr)
        sys.exit(2)
    if visible:
        print('Paper Mario user picker visible. Skipping this timing window.', file=sys.stderr)
        sys.exit(3)
