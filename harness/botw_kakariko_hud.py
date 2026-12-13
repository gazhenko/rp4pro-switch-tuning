#!/usr/bin/env python3
"""Check saved Kakariko walk screenshots for the three-heart HUD and minimap.

Run offline with Pillow, after capture. This is specific to shot.sh at
800×449, the early village save and the standard HUD. Check the route and
graphics by eye too. An interruption between screenshots can go unseen.
"""
import argparse
from pathlib import Path

from PIL import Image


def visible(image):
    if image.size != (800, 449):
        return False
    rgb = image.convert("RGB")
    pixels = rgb.load()
    # Hearts are small red shapes, below the emulator's FPS overlay.
    for left in (30, 44, 58):
        red = 0
        for y in range(21, 39):
            for x in range(left, left + 12):
                r, g, b = pixels[x, y]
                red += r > 162 and r - g > 88 and r - b > 66
        if red < 15:
            return False
    # Most of this save's map is still dark. Test inside its circular edge.
    dark = total = 0
    for y in range(341, 420):
        for x in range(673, 752):
            if (x - 712) ** 2 + (y - 380) ** 2 < 40 ** 2:
                total += 1
                dark += max(pixels[x, y]) < 78
    return dark > 0.75 * total


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("screenshots", type=Path, nargs="+")
    paths = cli.parse_args().screenshots
    failed = []
    for path in paths:
        with Image.open(path) as image:
            if not visible(image):
                failed.append(path)
    for path in failed:
        print(f"Check for interrupted gameplay in {path}")
    print(f"Village HUD visible in {len(paths) - len(failed)} of {len(paths)} screenshots")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
