#!/usr/bin/env python3
"""Render passes per guest frame and why Eden ended them, from an Eden RP4 trace.
renderpasses.py <trace dir> <unstripped libyuzu-android.so>"""
import collections, glob, os, struct, subprocess, sys

d, so = sys.argv[1], sys.argv[2]
tc = glob.glob(os.path.expanduser('~/Library/Android/sdk/ndk/*/toolchains/llvm/prebuilt/*/bin'))[0]
recs = sorted(struct.iter_unpack('<QIHHII', open(os.path.join(d, 'rp4-trace.bin'), 'rb').read()))
nm = subprocess.run([f'{tc}/llvm-nm', '-C', so], capture_output=True, text=True).stdout
emit = next(int(l.split()[0], 16) for l in nm.splitlines() if l.endswith('Common::Rp4Trace::Emit(Common::Rp4Trace::Ev, unsigned short, unsigned int)'))

q = [ns for ns, tid, ev, ph, a, _ in recs if ev == 13]
begins = [ns for ns, tid, ev, ph, a, _ in recs if ev == 21]
ends = [(ns, a) for ns, tid, ev, ph, a, _ in recs if ev == 22]
fbs = collections.Counter(a for ns, tid, ev, ph, a, _ in recs if ev == 21)
frames = max(len(q) - 1, 1)
print(f'{len(begins)} render passes over {frames} guest frames: {len(begins)/frames:.1f} per frame; '
      f'{len(fbs)} distinct framebuffers')

reasons = collections.Counter(a for ns, a in ends)
names = {0: 'other (submit / flush / end of frame)', 1: 'framebuffer switch'}
addrs = [r for r in reasons if r > 1]
if addrs:
    pcs = [hex(emit + (r if r < 2**31 else r - 2**32)) for r in addrs]
    out = subprocess.run([f'{tc}/llvm-symbolizer', '-C', '-e', so, '--functions=short'] + pcs,
                         capture_output=True, text=True).stdout.strip().split('\n\n')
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
    print(f'\nAttachment pixels loaded at pass begin: {sum(imgs)/frames/1e6:.1f} M per frame '
          f'(full-screen 1280x720 = 0.92 M); passes >= 1280x720: {sum(1 for p in px if p >= 921600)/frames:.1f} per frame')
    sizes = collections.Counter(((a & 0x3fff), ((a >> 14) & 0x3fff), (a >> 28)) for a in areas)
    print('Most common pass sizes (w, h, images): per frame')
    for k, n in sizes.most_common(8):
        print(f'  {k}: {n/frames:.2f}')
clears = [a for ns, tid, ev, ph, a, _ in recs if ev == 24]
if clears:
    c = collections.Counter(clears)
    print(f'\nClears per frame: {len(clears)/frames:.1f}; first op in pass AND full area: '
          f'{sum(n for k, n in c.items() if k & 1 and k & 2)/frames:.1f}')
    for k, n in c.most_common(8):
        flags = [nm for b, nm in ((1, 'first'), (2, 'full'), (4, 'rgba'), (8, 'depth'), (16, 'masked')) if k & b]
        print(f'  {n/frames:5.2f}  {"+".join(flags)}')
