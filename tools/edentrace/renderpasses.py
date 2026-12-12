#!/usr/bin/env python3
"""Render passes per guest frame and why Eden ended them, from an Eden RP4 trace.
renderpasses.py <trace dir> [matching unstripped libyuzu-android.so] [--following]

Use --following to group the next render pass by the reason the previous
one ended. It counts changes of target as well as reuse of the same target.

Omit the library to inspect old traces without resolving their caller addresses."""
import collections, glob, os, struct, subprocess, sys

d = sys.argv[1]
show_following = sys.argv[-1] == '--following'
args = sys.argv[2:-1] if show_following else sys.argv[2:]
so = args[0] if args else None
recs = sorted(struct.iter_unpack('<QIHHII', open(os.path.join(d, 'rp4-trace.bin'), 'rb').read()))

q = [ns for ns, tid, ev, ph, a, _ in recs if ev == 13]
if len(q) < 2 or len(recs) >= 1 << 20:
    raise SystemExit('Need complete guest intervals and an unsaturated trace')
recs = [r for r in recs if q[0] <= r[0] < q[-1]]
begins = [ns for ns, tid, ev, ph, a, _ in recs if ev == 21]
ends = [(ns, a) for ns, tid, ev, ph, a, _ in recs if ev == 22]
fbs = collections.Counter(a for ns, tid, ev, ph, a, _ in recs if ev == 21)
frames = len(q) - 1
print(f'{len(begins)} render passes over {frames} guest frames: {len(begins)/frames:.1f} per frame; '
      f'{len(fbs)} distinct framebuffers')

reasons = collections.Counter(a for ns, a in ends)
names = {0: 'other (submit / flush / end of frame)', 1: 'framebuffer switch',
         2: 'flush deferred clear'}
addrs = [r for r in reasons if r not in names]
if addrs and so:
    tc = glob.glob(os.path.expanduser('~/Library/Android/sdk/ndk/*/toolchains/llvm/prebuilt/*/bin'))[0]
    nm = subprocess.run([f'{tc}/llvm-nm', '-C', so], capture_output=True, text=True, check=True).stdout
    emit = next(int(l.split()[0], 16) for l in nm.splitlines() if l.endswith('Common::Rp4Trace::Emit(Common::Rp4Trace::Ev, unsigned short, unsigned int)'))
    # The trace holds __builtin_return_address(0). On the RP4 (AArch64)
    # the call instruction is four bytes before this return address.
    pcs = [hex(emit + (r if r < 2**31 else r - 2**32) - 4) for r in addrs]
    out = subprocess.run([f'{tc}/llvm-symbolizer', '-C', '-e', so, '--functions=short'] + pcs,
                         capture_output=True, text=True, check=True).stdout.strip().split('\n\n')
    for r, o in zip(addrs, out):
        lines = o.strip().splitlines()
        names[r] = f'{lines[0]} @ {os.path.basename(lines[1]) if len(lines) > 1 else "?"}'
print('\nRender pass ends by reason (per frame):')
for r, n in reasons.most_common(20):
    print(f'  {n/frames:6.2f}  {names.get(r, hex(r))}')

# Render pass sizes and clears (needs RpArea / ClearOp events, 2026-12-08 build or later).
areas = [a for ns, tid, ev, ph, a, _ in recs if ev == 23]
if areas:
    px = [(a & 0x3fff) * ((a >> 14) & 0x3fff) for a in areas]
    imgs = [px_ * ((a >> 28) & 0xf) for px_, a in zip(px, areas)]
    print(f'\nAttachment area at pass begin (does not imply a load): {sum(imgs)/frames/1e6:.1f} M per frame '
          f'(full-screen 1280x720 = 0.92 M); passes >= 1280x720: {sum(1 for p in px if p >= 921600)/frames:.1f} per frame')
    sizes = collections.Counter(((a & 0x3fff), ((a >> 14) & 0x3fff), (a >> 28)) for a in areas)
    # RpBegin and RpArea originate on the same thread. The trace contains
    # the low 32 bits of each handle, so this is a proxy for reopening it.
    pending, previous, last_end = {}, {}, {}
    repeats = collections.Counter()
    reopened = collections.Counter()
    following = collections.Counter()
    for _, tid, ev, _, arg, _ in recs:
        if ev == 21:
            if tid in pending:  # An intervening begin did not record its area.
                previous.pop(tid, None)
                last_end.pop(tid, None)
            pending[tid] = arg
        elif ev == 22:
            # A pass ended before its area was captured. A later area
            # cannot complete that begin or inherit its predecessor.
            if pending.pop(tid, None) is not None:
                previous.pop(tid, None)
            last_end[tid] = arg
        elif ev == 23 and tid in pending:
            pair = (pending.pop(tid), arg)
            reason = last_end.pop(tid, None)
            size = (arg & 0x3fff, (arg >> 14) & 0x3fff, arg >> 28)
            if show_following and reason is not None:
                following[reason, size] += 1
            if previous.get(tid) == pair:
                repeats[size] += 1
                if reason is not None:
                    reopened[size, reason] += 1
            previous[tid] = pair
    print(f'Consecutive passes with matching framebuffer ID and area per frame: {sum(repeats.values())/frames:.2f}')
    print('Most common pass sizes (w, h, images): per frame, of which consecutive matches')
    for k, n in sizes.most_common(8):
        print(f'  {k}: {n/frames:.2f}, {repeats[k]/frames:.2f}')
    if following:
        print('Next pass by previous end reason on the same thread (per frame)')
        for (reason, size), n in following.most_common(24):
            print(f'  {n/frames:.2f}  {names.get(reason, hex(reason))} -> {size}')
    if reopened:
        print('Pass ends followed by a matching framebuffer on the same thread (per frame)')
        for (size, reason), n in reopened.most_common(12):
            print(f'  {size}: {n/frames:.2f}  {names.get(reason, hex(reason))}')
clears = [a for ns, tid, ev, ph, a, _ in recs if ev == 24]
if clears:
    c = collections.Counter(clears)
    print(f'\nClears per frame: {len(clears)/frames:.1f}; first op in pass AND full area: '
          f'{sum(n for k, n in c.items() if k & 1 and k & 2)/frames:.1f}')
    for k, n in c.most_common(8):
        flags = [nm for b, nm in ((1, 'first'), (2, 'full'), (4, 'rgba'), (8, 'depth'), (16, 'masked')) if k & b]
        print(f'  {n/frames:5.2f}  {"+".join(flags)}')
