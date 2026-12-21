#!/usr/bin/env python3
"""Recognize MK8D's Grand Prix prompt or the coin (or rupee) and lap counters in raw adb screencap output."""
import struct
import sys


def visible(data, scene):
    if len(data) < 12:
        return False
    w, h, fmt = struct.unpack_from('<III', data)
    offset = len(data) - 4 * w * h
    if fmt not in (1, 2) or offset not in (12, 16) or not w or not h:
        return False

    # Relative to the 800x449 screenshots written by shot.sh.
    def region(left, top, right, bottom):
        for y in range(top * h // 449, bottom * h // 449, 2):
            for x in range(left * w // 800, right * w // 800, 2):
                i = offset + (y * w + x) * 4
                yield data[i], data[i + 1], data[i + 2]

    def yellow(box):
        pixels = list(region(*box))
        return sum(min(r, g) - b > 75 for r, g, b in pixels) > 0.65 * len(pixels)

    def coin(box):
        # Hyrule Circuit counts rupees: a green gem where the gold coin sits.
        pixels = list(region(*box))
        gold = sum(min(r, g) - b > 75 for r, g, b in pixels)
        rupee = sum(g - max(r, b) > 60 for r, g, b in pixels)
        return max(gold, rupee) > 0.65 * len(pixels)

    if scene == "prompt":
        return yellow((245, 200, 292, 252)) and yellow((502, 200, 551, 252))
    if scene != "race":
        return False
    # The flag is always a black and white checkerboard, even on bright tracks.
    flag = list(region(104, 407, 122, 424))
    return (coin((36, 411, 50, 423)) and
            sum(max(p) < 65 for p in flag) > 0.3 * len(flag) and
            sum(min(p) > 175 for p in flag) > 0.1 * len(flag))


if __name__ == '__main__':
    sys.exit(0 if visible(sys.stdin.buffer.read(), sys.argv[1]) else 1)
