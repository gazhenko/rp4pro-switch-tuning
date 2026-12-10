#!/usr/bin/env python3
"""GPU time per render pass (and per compute dispatch, shown as csXxYxZ groups with x0) from an Eden RP4 trace taken with debug.eden.gpuprof=1.
gpupasses.py <trace dir>: groups passes by (width x height, attachments, framebuffer) and prints GPU ms per guest
frame. Times are TOP_OF_PIPE before vkCmdBeginRenderPass to BOTTOM_OF_PIPE after the post-pass barrier, so on a tiler
they include the pass's vertex/tiling work and any wait for the previous pass."""
import collections, os, struct, sys

d = sys.argv[1]
recs = sorted(struct.iter_unpack('<QIHHII', open(os.path.join(d, 'rp4-trace.bin'), 'rb').read()))
frames = max(sum(1 for r in recs if r[2] == 13) - 1, 1)  # QueueBuffer
info = {}          # query pair index -> pass key, set at begin
last_fb = last_area = None
last_disp = last_dim = None  # set by GpuDispatch/GpuDispatchDim (27/28) just before a dispatch's GpuPassIdx
pending_read = None
by_key = collections.defaultdict(list)
for ns, tid, ev, ph, a, _ in recs:
    if ev == 27:
        last_disp = a
    elif ev == 28:
        last_dim = a
    elif ev == 21:
        last_fb = a
        last_disp = None
    elif ev == 23:
        last_area = a
    elif ev == 25:
        if a & 0x80000000:
            pending_read = a & 0x7fffffff
        else:
            if last_disp is not None:
                gx, gy, gz = last_dim & 0x7ff, (last_dim >> 11) & 0x7ff, last_dim >> 22
                info[a] = (f'cs{gx}x{gy}x{gz}', 0, last_disp)
                last_disp = None
            else:
                w, h, n = last_area & 0x3fff, (last_area >> 14) & 0x3fff, (last_area >> 28) & 0xf
                info[a] = (f'{w}x{h}', n, last_fb)
    elif ev == 26 and pending_read is not None:
        if pending_read in info:
            by_key[info[pending_read]].append(a / 1e6)
        pending_read = None
total = sum(sum(v) for v in by_key.values())
npass = sum(len(v) for v in by_key.values())
print(f'{npass} timed passes over {frames} guest frames ({npass/frames:.1f} per frame); '
      f'summed pass GPU time {total/frames:.2f} ms per frame')
size = collections.defaultdict(lambda: [0, 0.0])
for (area, n, fb), v in by_key.items():
    size[(area, n)][0] += len(v); size[(area, n)][1] += sum(v)
print('\nBy size and attachment count:  passes/frame  ms/frame  avg ms')
for (area, n), (c, t) in sorted(size.items(), key=lambda kv: -kv[1][1])[:20]:
    print(f'  {area:>10} x{n}  {c/frames:12.1f}  {t/frames:8.2f}  {t/c:6.3f}')
print('\nHeaviest framebuffers:  size  att  passes/frame  ms/frame  avg ms  max ms')
for (area, n, fb), v in sorted(by_key.items(), key=lambda kv: -sum(kv[1]))[:15]:
    print(f'  {fb:08x}  {area:>10} x{n}  {len(v)/frames:8.1f}  {sum(v)/frames:8.2f}  {sum(v)/len(v):6.3f}  {max(v):6.2f}')
