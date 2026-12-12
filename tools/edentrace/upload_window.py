"""Reduce Eden RP4 upload logs to complete two-second samples within a walk."""
import json
from pathlib import Path
import re
import sys

FIELDS = ('in_order', 'in_order_KiB', 'early', 'early_KiB',
          'inline_ordered', 'inline_ordered_KiB', 'inline_early', 'inline_early_KiB',
          'open', 'draws', 'dma', 'cpu', 'index', 'vertex_1', 'vertex_2', 'indirect',
          'graphics_uniform', 'graphics_storage', 'graphics_texture', 'feedback',
          'compute_uniform', 'compute_storage', 'compute_texture', 'inline')


def window(lines, start, end):
    previous = None
    rows = []
    duration = 0
    for line in lines:
        if 'uploads/2s: ' not in line:
            continue
        now = float(line.split()[0])
        if previous is not None and start <= previous < now <= end:
            dt = now - previous
            if not 1.8 <= dt <= 2.5:
                raise ValueError('Missing or delayed upload counter')
            nums = list(map(int, re.findall(r'\d+', line.split('uploads/2s: ', 1)[1])))
            if len(nums) != len(FIELDS):
                raise ValueError('Unexpected upload log layout')
            entry = dict(zip(FIELDS, nums))
            if sum(nums[10:]) != entry['open'] or entry['open'] < entry['draws']:
                raise ValueError('Inconsistent split counts')
            rows.append(entry)
            duration += dt
        previous = now
    if not rows:
        raise ValueError('No complete samples in window')
    totals = {key: sum(r[key] for r in rows) for key in FIELDS}
    return dict(samples=len(rows), seconds=round(duration, 3), totals=totals,
                per_second={k: round(v / duration, 2) for k, v in totals.items() if v})


if __name__ == '__main__':
    begin, end = map(float, Path(sys.argv[2]).read_text().split())
    print(json.dumps(window(Path(sys.argv[1]).read_text().splitlines(), begin, end), indent=2))
