#!/usr/bin/env python3
"""Count white highlights in unmodified 800 px Mario Kart captures from shot.sh.

Compare matched shots visually. The box can include road lights or item
effects, and a screen-wide flash can be intentional. No pass/fail threshold.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def measure(image):
    if image.size not in ((800, 449), (800, 450)):
        raise ValueError('Expected an 800×449 or 800×450 shot.sh capture')
    minimum = np.asarray(image.convert('RGB')).min(axis=2)
    box = minimum[280:381, 340:460]
    return {
        'white_in_box': int((box == 255).sum()),
        'near_white_in_box': int((box >= 250).sum()),
        'near_white_scene_pct': round(100 * float((minimum[25:] >= 250).mean()), 3),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('captures', type=Path, nargs='+')
    for path in parser.parse_args().captures:
        with Image.open(path) as shot:
            print(json.dumps({'file': path.name, **measure(shot)}))
