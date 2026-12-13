#!/usr/bin/env python3
"""Map np93 direct draws to render areas and simultaneous PanVK timings.

Elements count indices (or vertices for nonindexed draws) times instances.
They are not unique vertices, shader invocations, or triangles. Indirect
commands contribute to draw counts only. Report guest interface metadata
separately from what the driver actually compiles.
"""
import argparse
from collections import Counter, defaultdict
import json
from math import sqrt
from pathlib import Path
import runpy
from statistics import median

cost = runpy.run_path(str(Path(__file__).with_name('pass_cost.py')))
EVENT = cost['EVENT']


def draw_frames(data):
    frames = cost['eden_frames'](data)
    if not frames:
        raise ValueError('No complete composition intervals')
    rows = {}
    current = None
    frame = None
    direct = 0
    closing = False
    for ns, tid, event, phase, arg, _ in EVENT.iter_unpack(data):
        if (event, phase) == (5, 0):
            # RenderAppletCaptureLayer can close the preceding pass just
            # inside Composite. Its draws still belong to the earlier frame.
            closing = current is not None or frame is None
            final = len(rows) == len(frames)
            thread = tid
            if final:
                if current is None:
                    break
            else:
                frame = rows[ns] = []
        if frame is None:
            continue
        if closing and event == 22 and tid == thread:
            closing = False
            current = None
            if final:
                break
            continue
        if closing and (event == 21 or (event, phase) == (5, 1)):
            if current is not None:
                raise ValueError('Missing end in composition')
            closing = False
        if event not in (22, 23, 4096, 4097) and event < 0x8000:
            continue
        if tid != thread or closing:
            raise ValueError('Draw outside the recording thread or pass')
        if event == 23:
            if current is not None:
                raise ValueError('Nested render pass')
            current = Counter()
            frame.append(current)
        elif current is None:
            raise ValueError('Draw or end outside a pass')
        elif event == 22:
            current = None
        elif event == 4097:
            raise ValueError('Too many instances to record')
        elif event == 4096:
            current['indirect'] += 1
        else:
            direct += 1
            written, unused = event & 63, (event >> 6) & 63
            if not 0 <= unused <= written <= 32:
                raise ValueError('Impossible varying counts')
            n = arg * phase
            current['direct'] += 1
            current['elements'] += n
            if event & 0x4000:
                current['indexed'] += n
            if event & 0x2000:
                current['demote'] += n
            if phase > 1:
                current['instanced'] += n
            if event & 0x1000:
                current['other_stages_or_feedback'] += n
            else:
                current['written_slots_x_elements'] += written * n
                current['unread_slots_x_elements'] += unused * n
                if unused:
                    current['with_unread_slots'] += n
    if current is not None or not direct or any(len(areas) != len(rows[t]) for t, areas in frames):
        raise ValueError('No np93 draw data or incomplete intervals')
    return frames, rows


def correlation(xs, ys):
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    xx, yy = sum((x-mx)**2 for x in xs), sum((y-my)**2 for y in ys)
    if xx * yy == 0:
        return None
    xy = sum((x-mx)*(y-my) for x, y in zip(xs, ys, strict=True))
    return round(xy / sqrt(xx * yy), 4)


def report(jobs, batches, frames, rows):
    matched, complete = cost['complete_intervals'](jobs, batches, frames)
    totals = Counter()
    per_area = defaultdict(list)
    measured = len(complete)
    for start, areas, run, _ in complete:
        active = defaultdict(Counter)
        for area, batch, inputs in zip(areas, run, rows[start], strict=True):
            row = active[area]
            row.update(inputs)
            row['passes'] += 1
            row['vtc_ns'] += batch['jobs'][0]['observed']
        for area, row in active.items():
            totals.update(row)
            per_area[area].append(row)
    if not measured or not totals['elements']:
        raise ValueError('No timed draws')

    def summarize(row):
        fields = ('passes', 'direct', 'indirect', 'elements', 'indexed', 'instanced',
                  'demote', 'other_stages_or_feedback', 'with_unread_slots',
                  'written_slots_x_elements', 'unread_slots_x_elements')
        out = {key: round(row[key] / measured, 3) for key in fields}
        out['vtc_ms'] = round(row['vtc_ns'] / (1e6 * measured), 4)
        return out

    areas = []
    for name, samples in per_area.items():
        total = Counter()
        for s in samples:
            total.update(s)
        item = dict(area=name, present=len(samples), **summarize(total))
        # Use active intervals for association. Padded zeroes would correlate
        # the absence of a pass with the absence of any work.
        xs = [s['elements'] for s in samples]
        ys = [s['vtc_ns'] for s in samples]
        calls = [s['direct'] + s['indirect'] for s in samples]
        item['when_present'] = dict(
            elements_median=median(xs), elements_max=max(xs),
            vtc_median_ms=round(median(ys) / 1e6, 4),
            vtc_max_ms=round(max(ys) / 1e6, 4),
            elements_vtc_r=correlation(xs, ys),
            calls_vtc_r=correlation(calls, ys))
        areas.append(item)
    return dict(matched=matched, measured=measured,
                per_interval=summarize(totals),
                areas=sorted(areas, key=lambda item: -item['elements']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('atom', type=Path)
    parser.add_argument('elf', type=Path)
    parser.add_argument('eden', type=Path)
    args = parser.parse_args()
    jobs, batches, _ = cost['read_jobs'](args.atom, args.elf)
    cost['classify'](batches, args.elf)
    print(json.dumps(report(jobs, batches, *draw_frames(args.eden.read_bytes())), indent=2))
