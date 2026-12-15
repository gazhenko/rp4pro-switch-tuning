"""Identify the full-energy HUD on Metroid Prime Remastered's Frigate pad.

The 800-pixel Android shots show 99 energy in different places in the two
views. The three cyan bomb indicators also need to be lit in ball mode.
Use a separate visual check for the location, movement and rendered effects.
"""
import argparse
from pathlib import Path

from PIL import Image


def mode(image):
    if image.size not in ((800, 449), (800, 450)):
        return "unknown"
    pixels = image.convert("RGB").load()

    def cyan(x, y, width, height, *, allow_white=False):
        count = 0
        for i in range(x, x + width):
            for j in range(y, y + height):
                r, g, b = pixels[i, j]
                if g > 150 and b > 165 and (b - r > 34 or (allow_white and g > 175 and b > 180)):
                    count += 1
        return count

    ball = cyan(313, 12, 32, 23)
    visor = cyan(313, 54, 32, 28)
    # A red gate light behind a bomb can wash its cyan center to white.
    # Require three lit indicators and at least two with the normal tint.
    bombs = (354, 369, 385)
    if (210 <= ball <= 340 and visor < 70
            and sum(cyan(x, 40, 12, 12) >= 22 for x in bombs) >= 2
            and all(cyan(x, 40, 12, 12, allow_white=True) >= 22 for x in bombs)):
        return "ball"
    if 205 <= visor <= 370 and ball < 70 and cyan(350, 41, 65, 11) < 45:
        return "visor"
    return "unknown"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expected", choices=("ball", "visor"))
    parser.add_argument("shots", nargs="+", type=Path)
    args = parser.parse_args()
    for shot in args.shots:
        with Image.open(shot) as image:
            view = mode(image)
        if view != args.expected:
            raise SystemExit(f"{shot.name} shows {view}, expected {args.expected}")
    print(f"Verified {args.expected} HUD in {len(args.shots)} images")

