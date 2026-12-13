"""Summarize sampled PanVK vertex shader pairs during an Android benchmark.

Take a private MESA threadtime log from the sample build. Mark the window
on the device immediately before and after the walk, including screenshots.
The compiler statistics are static estimates. Input counts include repeated
indices and instances. Neither measures actual GPU execution time.
"""
import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import runpy
from typing import NamedTuple
from zoneinfo import ZoneInfo


PREFIX = re.compile(
    r"(\d\d-\d\d \d\d:\d\d:\d\d\.\d+)\s+(\d+)\s+(\d+)\s+I MESA\s*:\s*"
    r"rp4: vs sample (\d+)/(\d+) (\d+) (\d+) (\d+) (\d+)"
    + r" (\d+(?:/\d+){5})" * 4
)


class Program(NamedTuple):
    registers: int
    instructions: int
    spills: int
    fills: int
    load_store_x16: int
    cycles_x16: int


class Draw(NamedTuple):
    targets: int
    inputs: int
    words: int
    pos: Program
    pos_alt: Program
    varying: Program
    varying_alt: Program


def samples(text, start, stop, duration, zone, *, margin=.020):
    if not 0 < duration <= stop - start < 2 * duration:
        raise ValueError("Invalid timing bracket")
    lo, hi = stop - duration + margin, start + duration - margin
    year = datetime.fromtimestamp(start, zone).year
    if year != datetime.fromtimestamp(stop, zone).year:
        raise ValueError("Split the run at the year boundary")
    seen = {}
    pid = None
    draws = []
    for line in text.splitlines():
        if "rp4: vs sample " not in line:
            continue
        m = PREFIX.fullmatch(line)
        if not m:
            raise ValueError("Malformed sample")
        date = datetime.strptime(f"{year}-{m[1]}", "%Y-%m-%d %H:%M:%S.%f")
        t = date.replace(tzinfo=zone).timestamp()
        if not lo <= t <= hi:
            continue
        if pid is not None and m[2] != pid:
            raise ValueError("More than one process")
        pid = m[2]
        index, call, targets, n, instances, words = map(int, m.groups()[3:9])
        if not 1 <= index <= call or targets > 8 or words > 255:
            raise ValueError("Invalid sample fields")
        if m[3] in seen:
            prev, last, ts = seen[m[3]]
            if index != prev + 1 or call <= last or t < ts:
                raise ValueError("Dropped or out-of-order sample")
        seen[m[3]] = index, call, t
        programs = [Program(*map(int, part.split("/"))) for part in m.groups()[9:]]
        if not words and (programs[0] != programs[1] or programs[2] != programs[3]):
            raise ValueError("Unselected programs must match when there is no alternative")
        draws.append(Draw(targets, n * instances, words, *programs))
    if not draws:
        raise ValueError("No samples inside the walk")
    return draws


def summarize(draws, cutoff=512):
    if cutoff <= 0:
        raise ValueError("Expected a positive cutoff")
    counts = Counter()
    for d in draws:
        counts["draws"] += 1
        counts["inputs"] += d.inputs
        if not d.words:
            continue
        counts["eligible_draws"] += 1
        counts["eligible_inputs"] += d.inputs
        counts["eligible_words"] += d.words
        if d.inputs < cutoff:
            continue
        counts["selected_draws"] += 1
        counts["selected_inputs"] += d.inputs
        counts["selected_words"] += d.words
        for name, base, alt in (("position", d.pos, d.pos_alt),
                                ("varying", d.varying, d.varying_alt)):
            if base.registers > 32 >= alt.registers:
                counts[name + "_to_full_inputs"] += d.inputs
            if base.registers <= 32 < alt.registers:
                counts[name + "_to_half_inputs"] += d.inputs
            if alt.spills > base.spills:
                counts[name + "_more_spills_inputs"] += d.inputs
            if base.load_store_x16 > alt.load_store_x16:
                counts[name + "_fewer_ls_inputs"] += d.inputs
            if alt.cycles_x16 > base.cycles_x16:
                counts[name + "_higher_cost_inputs"] += d.inputs
    return dict(counts)


def compare_counts(text, start, stop, duration, zone, cutoff=512):
    """Compare size selection over exactly the same draws on the same worker.

    The driver logs each sample before counting its draw. Start after the
    first in-window counter and include the sample leading up to the last.
    """
    tool = runpy.run_path(str(Path(__file__).with_name("dual_counts.py")))
    exact = tool["summarize"](text, start, stop, duration, zone)
    year = datetime.fromtimestamp(start, zone).year
    lines = text.splitlines()
    markers = []
    for i, line in enumerate(lines):
        m = tool["LINE"].fullmatch(line)
        if not m:
            continue
        when = datetime.strptime(f"{year}-{m[1]}", "%Y-%m-%d %H:%M:%S.%f")
        t = when.replace(tzinfo=zone).timestamp()
        if stop - duration + .001 <= t <= start + duration - .001:
            markers.append((i, m[2], m[3]))
    first, pid, tid = markers[0]
    last = markers[-1][0]
    window = []
    skipped = 0
    for line in lines[first + 1:last]:
        if "rp4: vs sample " in line:
            m = PREFIX.fullmatch(line)
            if not m or m[2] != pid:
                raise ValueError("Malformed sample or another process")
            if m[3] != tid:
                # A second worker draws now and then. Its draws are not
                # in the counter worker's totals, so leave them out.
                skipped += 1
                continue
            window.append(line)
    # Counter bounds already exclude the screenshot overhead. Use the
    # same offset here to avoid losing rows near a report boundary.
    draws = samples("\n".join(window), start, stop, duration, zone, margin=.001)
    sample = summarize(draws, cutoff)
    for key in ("draws", "inputs", "words"):
        eligible = sample.get("eligible_" + key, 0)
        if not eligible:
            raise ValueError(f"No eligible sampled {key}")
        selected = sample.get("selected_" + key, 0)
        exact[key]["sample_eligible"] = eligible
        exact[key]["sample_selected"] = selected
        exact[key]["sample_pct"] = round(100 * selected / eligible, 2)
    exact["other_worker_samples"] = skipped
    return exact


def study(draws, cutoffs=(128, 256, 512, 1024, 2048, 4096)):
    """Weigh each sampled pair by its inputs.

    Cycles are the compiler's static estimate per input, the larger of
    its arithmetic and load/store counts. Saved cycles compare the
    ordinary pair with the promoted pair over every eligible draw.
    "best_words_pct" is the least copying that reaches the same saving
    when draws are ranked by saved cycles per copied word.
    """
    def cost(pos, varying):
        return (pos.cycles_x16 + varying.cycles_x16) / 16

    def loads(pos, varying):
        return (pos.load_store_x16 + varying.load_store_x16) / 16

    inputs = sum(d.inputs for d in draws)
    if not inputs:
        raise ValueError("No sampled inputs")
    base = sum(d.inputs * cost(d.pos, d.varying) for d in draws)
    alt = sum(d.inputs * cost(d.pos_alt, d.varying_alt) for d in draws)
    rows = [(d.inputs * (cost(d.pos, d.varying) - cost(d.pos_alt, d.varying_alt)),
             d.words, d.inputs) for d in draws if d.words]
    saved = sum(r[0] for r in rows)
    words = sum(r[1] for r in rows)
    if saved <= 0 or not words:
        raise ValueError("No estimated saving")
    ranked = sorted(rows, key=lambda r: -r[0] / r[1])
    result = {
        "draws": len(draws),
        "inputs_per_draw": round(inputs / len(draws), 1),
        "cycles_per_input": round(base / inputs, 2),
        "promoted_cycles_per_input": round(alt / inputs, 2),
        "load_store_per_input": round(sum(d.inputs * loads(d.pos, d.varying) for d in draws) / inputs, 2),
        "promoted_load_store_per_input": round(
            sum(d.inputs * loads(d.pos_alt, d.varying_alt) for d in draws) / inputs, 2),
        "saved_pct_if_all_promoted": round(100 * saved / base, 2),
        "words_per_eligible_draw": round(words / len(rows), 2),
        "cutoffs": {},
    }
    for cutoff in cutoffs:
        chosen = [r for r in rows if r[2] >= cutoff]
        part = sum(r[0] for r in chosen)
        acc = best = 0
        for r in ranked:
            if acc >= part:
                break
            acc += r[0]
            best += r[1]
        result["cutoffs"][str(cutoff)] = {
            "draws_pct": round(100 * len(chosen) / len(rows), 2),
            "words_pct": round(100 * sum(r[1] for r in chosen) / words, 2),
            "saving_pct": round(100 * part / saved, 2),
            "best_words_pct": round(100 * best / words, 2),
        }
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("log", type=Path)
    p.add_argument("start", type=float)
    p.add_argument("stop", type=float)
    p.add_argument("duration", type=float)
    p.add_argument("zone", type=ZoneInfo)
    p.add_argument("--cutoff", type=int, default=512)
    p.add_argument("--check", action="store_true",
                   help="compare the sample with this build's draw counters")
    p.add_argument("--study", action="store_true",
                   help="estimate the saving and the copying for several cutoffs")
    args = p.parse_args()
    params = (args.log.read_text(), args.start, args.stop, args.duration, args.zone)
    if args.check:
        result = compare_counts(*params, args.cutoff)
    elif args.study:
        result = study(samples(*params))
    else:
        result = summarize(samples(*params), args.cutoff)
    print(json.dumps(result, indent=2, sort_keys=True))
