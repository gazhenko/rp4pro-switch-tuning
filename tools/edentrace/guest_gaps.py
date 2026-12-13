"""Show CPU and GPU work during gaps between guest frame submissions.

Pass a bench.py JSON file, rp4-trace.bin and a simultaneous GTL1 recording.
All three must use CLOCK_MONOTONIC. The CPU/GPU percentages only include
whole sample intervals inside a gap. JIT times are elapsed time on each
thread, including any preemption, clipped to the full gap. Overlapping
times on different threads must not be summed as wall time.
"""
import argparse
from bisect import bisect_left, bisect_right
import json
from pathlib import Path
import runpy
import struct

MS = 1_000_000
EVENT = struct.Struct('<QIHHII')
QUEUE = 13
TRANSLATE = 160  # Diagnostic builds only. Spans include emitting and registering a new block.


def counters(threads, samples, mhz, compilers):
    times = [row[0] for row in samples]
    if len(times) < 2 or any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError('Counter timestamps must increase')
    roles = []
    for core in range(3):
        found = [i for i, (_, role) in enumerate(threads) if role == f'CPUCore_{core}']
        # A child thread may inherit its creator's name. A translation event
        # identifies the actual JIT thread without guessing from CPU usage.
        if len(found) > 1:
            found = [i for i in found if threads[i][0] in compilers]
        if len(found) != 1:
            raise ValueError('Need exactly one of each game thread')
        roles.append(found[0])

    def measure(a, b):
        i, j = bisect_left(times, a), bisect_right(times, b) - 1
        if i >= j:
            raise ValueError('No complete sample in gap')
        elapsed = times[j] - times[i]
        gpu = sum(s[1] for s in samples[i + 1:j + 1])
        cpu = []
        for idx in roles:
            series = [s[5][idx] for s in samples[i:j + 1]]
            if any(x > y for x, y in zip(series, series[1:])):
                raise ValueError('Thread counter reset')
            cpu.append(round(100 * (series[-1] - series[0]) / elapsed, 2))
        return dict(sampled_ms=round(elapsed / MS, 3), game_cpu_pct=cpu,
                    gpu_pct=round(100 * gpu / (elapsed * mhz / 1000), 2))

    return times, [threads[i][0] for i in roles], measure


def report(bench, raw, threads, samples):
    start = bench['t0_ns']
    times = bench['frametimes_ms']
    if len(times) != bench['frames'] or not times or min(times) <= 0:
        raise ValueError('Missing display intervals')
    end = start + round(sum(times) * MS)
    mhz = bench['gpu_mhz_min']
    if not mhz or mhz <= 0 or mhz != bench['gpu_mhz_avg']:
        raise ValueError('Need matching minimum and mean GPU clock samples')
    if not raw or len(raw) % EVENT.size or len(raw) >= (1 << 20) * EVENT.size:
        raise ValueError('Empty, truncated or saturated Eden trace')
    # Preserve emission order when a new block starts in the same clock tick
    # as the previous block's end.
    events = sorted(EVENT.iter_unpack(raw), key=lambda event: event[0])
    compilers = {tid for _, tid, kind, phase, _, _ in events if kind == TRANSLATE and phase == 0}
    ticks, tids, measure = counters(threads, samples, mhz, compilers)
    if max(events[0][0], ticks[0]) > start or min(events[-1][0], ticks[-1]) < end:
        raise ValueError('Both captures must cover the full display window')

    queue = []
    opened = {}
    compilations = {tid: [] for tid in tids}
    traced = False
    for ns, tid, kind, phase, _, _ in events:
        if kind == QUEUE and phase == 2 and start <= ns <= end:
            queue.append(ns)
        if kind != TRANSLATE or tid not in compilations:
            continue
        traced = True
        if phase == 0 and tid not in opened:
            opened[tid] = ns
        elif phase == 1 and tid in opened:
            compilations[tid].append((opened.pop(tid), ns))
        elif start <= ns <= end:
            raise ValueError('Unpaired JIT event in measured interval')
    if any(t < end for t in opened.values()) or len(queue) < 2:
        raise ValueError('Incomplete JIT or guest queue trace')

    gaps = []
    for a, b in zip(queue, queue[1:]):
        if b - a < 50 * MS:
            continue
        jit = None
        if traced:
            jit = [round(sum(max(0, min(y, b) - max(x, a)) for x, y in compilations[t]) / MS, 3)
                   for t in tids]
        gaps.append(dict(start_ms=round((a - start) / MS, 3), guest_ms=round((b - a) / MS, 3),
                         compile_ms=jit, **measure(a, b)))
    return dict(guest_intervals=len(queue) - 1, gpu_mhz=mhz, window=measure(start, end), gaps=gaps)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('bench', 'trace', 'usage'):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    gtl = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'gtl/gtl.py'))
    print(json.dumps(report(json.loads(args.bench.read_text()), args.trace.read_bytes(),
                            *gtl['load_samples'](args.usage)), indent=2))
