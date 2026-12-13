#!/usr/bin/env python3
"""Estimate job-slot occupancy by render area in simultaneous RP4 PanVK and Eden traces.

Uses a unique sequence of pass counts between pairs of composition blits.
The driver records when it observes completion, not hardware timestamps.
"""
import argparse
from collections import Counter
from statistics import median
import json
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parent
EVENT = runpy.run_path(str(ROOT.parent / 'edentrace/presentation.py'))['EVENT']
read_jobs = runpy.run_path(str(ROOT / 'jobs.py'))['read']


def eden_frames(data):
    if len(data) % EVENT.size or len(data) >= (1 << 20) * EVENT.size:
        raise ValueError('Truncated or saturated trace')
    frames = []
    thread = None
    wait_area = False
    for ns, tid, event, phase, arg, _ in EVENT.iter_unpack(data):
        if event == 25:
            raise ValueError('Disable the GPU timestamp profiler')
        if (event, phase) == (5, 0):
            if frames and (thread != tid or wait_area or ns <= frames[-1][0]):
                raise ValueError('Inconsistent Eden frame boundary')
            thread = tid
            frames.append((ns, []))
        elif frames and event in (21, 23):
            if tid != thread or phase != 2 or wait_area != (event == 23):
                raise ValueError('Bad render area sequence')
            wait_area = event == 21
            if event == 23:
                width, height, images = arg & 16383, (arg >> 14) & 16383, arg >> 28
                if not (width and height and images):
                    raise ValueError('Empty render area')
                frames[-1][1].append(f'{width}x{height}/{images}')
    return frames[:-1]


def classify(batches, elf):
    sites = sorted({b['site'] for b in batches if b['site']})
    out = subprocess.run(['llvm-symbolizer', '--obj=' + str(elf), '--inlines', '--demangle',
                          '--output-style=LLVM'], input=''.join(hex(v) + '\n' for v in sites),
                         capture_output=True, text=True, check=True)
    labels = {}
    for site, call in zip(sites, out.stdout.strip().split('\n\n'), strict=True):
        if 'Vulkan::Scheduler::RequestRenderpass(' in call:
            labels[site] = 'pass'
        elif 'Vulkan::BeginRenderPass(' in call:
            labels[site] = 'compose'
    for batch in batches:
        batch['kind'] = labels.get(batch['site'], 'other')


def bind_frames(frames, batches):
    # These recordings draw the applet and display layer once each. The two
    # helper passes occur consecutively and are outside RequestRenderpass.
    marks = [i for i, b in enumerate(batches) if b['kind'] == 'compose']
    if len(marks) < 6 or len(marks) % 2 or any(
            b != a + 1 for a, b in zip(marks[::2], marks[1::2])):
        raise ValueError('Expected adjacent pairs of composition batches')
    runs = [[p for p in batches[a:b] if p['kind'] == 'pass']
            for a, b in zip(marks[::2], marks[2::2])]
    counts = [len(passes) for _, passes in frames]
    pattern = list(map(len, runs))
    hits = [i for i in range(len(frames)-len(runs)+1) if counts[i:i+len(runs)] == pattern]
    if len(hits) != 1:
        raise ValueError('Pass counts do not uniquely match the Eden trace')
    return [(frames[hits[0]+i], batches[marks[2*i]], run) for i, run in enumerate(runs)]


def time_slots(jobs):
    for slot in ('vtc', 'frag'):
        prev = None
        for job in sorted((j for j in jobs if j['k'] == slot), key=lambda j: j['c']):
            if prev is not None and job['c'] >= job['ready'] and all(
                    dep and dep['c'] is not None for dep in job['dep_recs']):
                job['observed'] = job['c'] - max(prev, job['ready'])
                job['gap'] = max(0, job['ready'] - max(prev, job['f']))
            prev = job['c']


def complete_intervals(jobs, batches, frames):
    """Match once and apply the identical timing coverage check to all reports."""
    matches = bind_frames(frames, batches)
    time_slots(jobs)
    complete = []
    for (start, sizes), compose, run in matches:
        if not compose['jobs'] or not run:
            continue
        # Require both job slots and complete timing for every pass in the interval.
        if any([j['k'] for j in p['jobs']] != ['vtc', 'frag'] or
               any('observed' not in j for j in p['jobs']) for p in run):
            continue
        delay = compose['jobs'][0]['q'] - start
        if delay < 0:
            raise ValueError('Composition job was queued before its Eden marker')
        complete.append((start, sizes, run, delay))
    return len(matches), complete


def measure(jobs, batches, frames):
    matched, complete = complete_intervals(jobs, batches, frames)
    costs = Counter()
    samples = Counter()
    records = []
    offsets = []
    for _, sizes, run, delay in complete:
        offsets.append(delay)
        per_frame = Counter()
        records.append(per_frame)
        for size, batch in zip(sizes, run, strict=True):
            samples[size] += 1
            for job in batch['jobs']:
                k = job['k']
                per_frame[size, k] += job['observed']
                costs[size, k] += job['observed']
                costs[size, k + '_gap'] += job['gap']
    used = len(records)
    if not used:
        raise ValueError('No complete intervals with both job slots')
    areas = []
    for size, count in samples.items():
        area = dict(area=size, passes=count, passes_per_interval=round(count/used, 3))
        for field in ('vtc', 'frag', 'vtc_gap', 'frag_gap'):
            area[field + '_ms'] = round(costs[size, field] / used / 1e6, 4)
        for field in ('vtc', 'frag'):
            times = sorted(row[size, field] for row in records)
            area[field + '_median_ms'] = round(median(times) / 1e6, 4)
            area[field + '_p90_ms'] = round(times[(9 * used - 1) // 10] / 1e6, 4)
        area['intervals_present'] = sum((size, 'vtc') in row for row in records)
        areas.append(area)
    return dict(matched_intervals=matched, measured_intervals=used,
                composition_queue_delay_ms=[round(f(offsets)/1e6, 3) for f in (min, max)],
                areas=sorted(areas, key=lambda d: -max(d['vtc_ms'], d['frag_ms'])))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('atom', type=Path, help='PanVK job trace with matching .stk file')
    cli.add_argument('elf', type=Path, help='matching unstripped Eden library')
    cli.add_argument('eden', type=Path, help='simultaneous rp4-trace.bin')
    args = cli.parse_args()
    jobs, batches, counts = read_jobs(args.atom, args.elf)
    classify(batches, args.elf)
    result = measure(jobs, batches, eden_frames(args.eden.read_bytes()))
    print(json.dumps(dict(chains=counts, **result), indent=2))
