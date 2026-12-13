#!/usr/bin/env python3
"""Estimate horizontal framing changes in RP4 Kakariko road screenshots.

Use at corresponding points in two walks. Positive displacement means
features moved right in the second image. The estimate measures a shift
on screen, not a camera angle. Requires Pillow and NumPy.
"""
import argparse
import json
from pathlib import Path
import runpy
import statistics

import numpy as np
from PIL import Image

visible = runpy.run_path(str(Path(__file__).with_name('botw_kakariko_hud.py')))['visible']
WIDTH = 400
HALF = 14
VERTICAL_SEARCH = 8
MIN_PATCHES = 5


def grayscale(image):
    if not visible(image):
        raise ValueError('Expected a Kakariko gameplay screenshot with the standard HUD')
    return np.asarray(image.resize((WIDTH, 225)).convert('L'), dtype=np.float32)


def match(a, b, x, y):
    # Search a horizontal band, allowing a little vertical camera motion.
    r = HALF
    template = a[y-r:y+r, x-r:x+r]
    template = template - template.mean()
    energy = (template**2).sum()
    if energy < template.size * 25:
        return None
    lo, hi = max(r, x-80), min(WIDTH-r, x+80)
    h = r + VERTICAL_SEARCH
    strip = b[y-h:y+h, lo-r:hi+r]
    windows = np.lib.stride_tricks.sliding_window_view(strip, template.shape)
    norm = ((windows**2).sum(axis=(2, 3)) -
            windows.sum(axis=(2, 3))**2 / template.size)
    dot = np.einsum('ijkl,kl->ij', windows, template)
    scores = dot / np.sqrt(np.maximum(1, norm * energy))
    i, j = np.unravel_index(scores.argmax(), scores.shape)
    if scores[i, j] < 0.7 or i in (0, scores.shape[0]-1) or j in (0, scores.shape[1]-1):
        return None
    return int(lo+j-x)


def compare(reference, image):
    a, b = grayscale(reference), grayscale(image)
    # Sample scenery at three heights on either side of the player.
    columns = (65, 104, 143, 174, 229, 260, 296, 335)
    offsets = [match(a, b, x, y) for x in columns for y in (58, 91, 123)]
    found = [n for n in offsets if n is not None]
    if len(found) < MIN_PATCHES:
        raise ValueError('Too few matching scenery patches')
    dx = statistics.median(found)
    spread = statistics.median(abs(n - dx) for n in found)
    if spread > 8 or sum(abs(n - dx) <= 8 for n in found) < MIN_PATCHES:
        raise ValueError('Inconsistent scenery displacement')
    return dict(matches=len(found), shift_pct=round(100 * dx / WIDTH, 3),
                median_deviation_pct=round(100 * spread / WIDTH, 3))


def compare_files(reference, candidate):
    with Image.open(reference) as ref, Image.open(candidate) as new:
        return compare(ref, new)


def walks(reference, candidate):
    """Compare both ends of both walks, keeping missing matches visible."""
    report = {}
    for checkpoint in ('r1-pre', 'r1-end', 'r2-pre', 'r2-end'):
        suffix = '-' + checkpoint + '.png'
        try:
            report[checkpoint] = compare_files(str(reference) + suffix, str(candidate) + suffix)
        except (ValueError, OSError) as exc:
            report[checkpoint] = {'error': str(exc)}
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--walks', action='store_true',
                     help='Supply two shot path prefixes, omitting -r1-pre.png etc.')
    cli.add_argument('reference', type=Path)
    cli.add_argument('candidate', type=Path)
    args = cli.parse_args()
    if args.walks:
        report = walks(args.reference, args.candidate)
        print(json.dumps(report, indent=2))
        return int(any('error' in v for v in report.values()))
    try:
        print(json.dumps(compare_files(args.reference, args.candidate)))
    except (ValueError, OSError) as exc:
        cli.error(str(exc))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
