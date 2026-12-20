#!/usr/bin/env python3
"""scenelog.py OUTDIR [EVERY_S] : log MK8D race/menu transitions to OUTDIR/events.jsonl until OUTDIR/STOP exists.
Each race (coin and lap counters visible) becomes {"wall", "note": "race N"}; leaving it logs "menu".
OUTDIR/races holds the count of finished races. Uses raw screencaps (no PNG encode) every EVERY_S (4) seconds.

Stuck kart: during a race, the upper middle of the screen (above the kart, left of the minimap) is sampled at
240 points. If it barely changes for STUCK_READS (3) reads in a row, the kart is pinned against something (Smart
Steering does not reverse), so OUTDIR/STUCK is created for autopilot2.sh, which backs out, and the read is logged
to OUTDIR/stuck.jsonl. Every read's motion score goes to OUTDIR/motion.log."""
import json, os, struct, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mk8d_hud import visible

STUCK_DIFF = float(os.environ.get('STUCK_DIFF', 6.0))
STUCK_READS = int(os.environ.get('STUCK_READS', 3))


def signature(data):
    w, h, fmt = struct.unpack_from('<III', data)
    off = len(data) - 4 * w * h
    out = []
    for gy in range(12):
        y = (30 + gy * 200 // 12) * h // 449  # 800x449 reference: y 30-230, above the kart
        for gx in range(20):
            x = (100 + gx * 500 // 20) * w // 800  # x 100-600, left of the minimap
            i = off + (y * w + x) * 4
            out.append(data[i] + data[i + 1] + data[i + 2])
    return out


out = Path(sys.argv[1]); every = float(sys.argv[2]) if len(sys.argv) > 2 else 4.0
ev = out / 'events.jsonl'; state = None; races = 0; miss = 0; prev = None; still = 0
def log(note, f='events.jsonl'):
    with (out / f).open('a') as fh:
        fh.write(json.dumps({'wall': round(time.time(), 3), 'note': note}) + '\n')
while not (out / 'STOP').exists():
    t = time.time()
    try:
        d = subprocess.run(['adb', 'exec-out', 'screencap'], capture_output=True, timeout=8).stdout
        race = visible(d, 'race')
        sig = signature(d) if race else None
    except Exception:
        race = None; sig = None
    if race is not None:
        # One missed HUD read (item flash, lightning) must not end a race: need two in a row.
        if state == 'race' and not race:
            miss += 1
            if miss >= 2:
                state = 'menu'; races += 1; log('menu'); (out / 'races').write_text(str(races))
        elif race and state != 'race':
            state = 'race'; miss = 0; still = 0; prev = None; log(f'race {races + 1}')
        elif race:
            miss = 0
        elif state is None:
            state = 'menu'; log('menu')
    if sig is not None and state == 'race':
        if prev is not None:
            diff = sum(abs(a - b) for a, b in zip(sig, prev)) / (3.0 * len(sig))
            with (out / 'motion.log').open('a') as fh:
                fh.write(f'{t:.1f} {diff:.2f}\n')
            still = still + 1 if diff < STUCK_DIFF else 0
            if still >= STUCK_READS and not (out / 'STUCK').exists():
                (out / 'STUCK').touch(); log(f'stuck in race {races + 1} (motion {diff:.2f})', 'stuck.jsonl'); still = 0
        prev = sig
    else:
        prev = None; still = 0
    time.sleep(max(0.5, every - (time.time() - t)))
