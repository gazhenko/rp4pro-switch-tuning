"""Count 8x8 B10G11R11 copies on complete guest intervals in an np76 trace."""
from pathlib import Path
import collections
import json
import struct
import sys


def count(data):
    rec = struct.Struct('<QIHHII')
    if len(data) >= (1 << 20) * rec.size:
        raise ValueError("Trace buffer filled")
    frames = [t for t, _, k, _, _, _ in rec.iter_unpack(data) if k == 13]
    if len(frames) < 2 or frames != sorted(frames):
        raise ValueError("Need two or more ordered QueueBuffer events")
    n = len(frames) - 1
    stats = collections.Counter()
    levels = collections.Counter()
    widths = collections.Counter()
    for t, _, k, phase, arg, _ in rec.iter_unpack(data):
        if not (frames[0] <= t < frames[-1]) or phase != 2:
            continue
        stats[k] += 1
        if k == 91:
            levels[arg] += 1
        if k == 92:
            widths[f'{arg & 65535} to {arg >> 16}'] += 1
    if not stats[90] and not stats[92]:
        raise ValueError("No np76 cube or copy events")
    return dict(guest_intervals=n, passes=stats[21], passes_per_frame=round(stats[21]/n, 3),
                lookups=stats[90], six_face_matches=stats[91], matches_by_level=dict(sorted(levels.items())),
                copies=stats[92], copies_per_frame=round(stats[92]/n, 3),
                copies_by_parent_width=dict(sorted(widths.items())))


if __name__ == '__main__':
    print(json.dumps(count(Path(sys.argv[1]).read_bytes()), indent=2))
