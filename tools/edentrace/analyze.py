#!/usr/bin/env python3
"""Analyze an Eden RP4 frame-pipeline trace (rp4-trace.bin + rp4-trace-threads.txt).
analyze.py <dir with the two files>

Prints per-thread time in each traced span, guest frame intervals (QueueBuffer to QueueBuffer), and for slow vs
normal frames how long the guest was blocked on the GPU thread, on DequeueBuffer, and how busy the GPU thread was."""
import collections, os, statistics, struct, sys

EV = ['Vsync', 'HwcAcquire', 'ReqComposite', 'GpuCmd', 'PushWait', 'RvComposite', 'GetFrame', 'PresentCopy',
      'AcquireImage', 'QueuePresent', 'Submit', 'SemWait', 'Dequeue', 'Queue', 'WorkerWait', 'LayerWait', 'Finish',
      'AdaptDraw', 'AppletCapture', 'Screenshot', 'CompFlush', 'RpBegin', 'RpEnd', 'RpArea', 'ClearOp',
      'GpuPassIdx', 'GpuPassTime', 'GpuDispatch', 'GpuDispatchDim']
d = sys.argv[1]
raw = open(os.path.join(d, 'rp4-trace.bin'), 'rb').read()
recs = sorted(struct.iter_unpack('<QIHHII', raw))
names = {}
for line in open(os.path.join(d, 'rp4-trace-threads.txt')):
    if line.startswith('#'):
        continue
    tid, _, name = line.strip().partition(' ')
    names[int(tid)] = name or tid
t0, t1 = recs[0][0], recs[-1][0]
secs = (t1 - t0) / 1e9
print(f'{len(recs)} events over {secs:.2f} s')

# Spans: match B/E per (tid, ev) with a stack.
stacks = collections.defaultdict(list)
spans = []  # (tid, ev, start, end, arg)
instants = []
for ns, tid, ev, ph, arg, _ in recs:
    # The np54 mutex events can cross host threads. Analyze them with
    # arbitration.py instead of matching their endpoints by TID here.
    if ev >= len(EV):
        continue
    if ph == 0:
        stacks[(tid, ev)].append((ns, arg))
    elif ph == 1:
        if stacks[(tid, ev)]:
            s, a = stacks[(tid, ev)].pop()
            spans.append((tid, ev, s, ns, arg))
    else:
        instants.append((ns, tid, ev, arg))

print('\n== Time in spans (ms per second of trace), per thread ==')
agg = collections.defaultdict(list)
for tid, ev, s, e, a in spans:
    agg[(names.get(tid, str(tid)), EV[ev])].append((e - s) / 1e6)
for (tn, en), v in sorted(agg.items(), key=lambda kv: -sum(kv[1])):
    v.sort()
    print(f'{tn:18s} {en:13s} n={len(v):6d} total={sum(v)/secs:7.1f} ms/s  mean={statistics.mean(v):6.2f}  '
          f'p50={v[len(v)//2]:6.2f}  p95={v[int(len(v)*.95)]:6.2f}  max={v[-1]:6.2f}')

q = [ns for ns, tid, ev, a in instants if EV[ev] == 'Queue']
acq = collections.Counter(a & 15 for ns, tid, ev, a in instants if EV[ev] == 'HwcAcquire')
print(f'\nHwcAcquire per vsync: {dict(acq)}  (0 none, 1 new frame, 2 repeated)')
if len(q) > 2:
    iv = [(q[i + 1] - q[i]) / 1e6 for i in range(len(q) - 1)]
    print(f'Guest QueueBuffer: {len(q)} frames, {len(q)/secs:.2f}/s; interval p50 {sorted(iv)[len(iv)//2]:.2f} ms')
    hist = collections.Counter(min(int(x // 2) * 2, 60) for x in iv)
    print('interval histogram (ms):', ' '.join(f'{k}:{hist[k]}' for k in sorted(hist)))

    def in_window(ev, a, b, tid_filter=None):
        tot = 0.0
        for tid, e, s, en, arg in spans:
            if EV[e] != ev or (tid_filter and names.get(tid, '') != tid_filter):
                continue
            lo, hi = max(s, a), min(en, b)
            if hi > lo:
                tot += (hi - lo) / 1e6
        return tot

    print('\n== Per guest frame (QueueBuffer interval): slow (> 20 ms) vs normal ==')
    rows = {'slow': [], 'normal': []}
    for i in range(len(q) - 1):
        a, b = q[i], q[i + 1]
        r = dict(iv=(b - a) / 1e6, push=in_window('PushWait', a, b), deq=in_window('Dequeue', a, b),
                 gpu=in_window('GpuCmd', a, b, 'GPU'), rvc=in_window('RvComposite', a, b),
                 getf=in_window('GetFrame', a, b), req=in_window('ReqComposite', a, b),
                 sem=in_window('SemWait', a, b), ww=in_window('WorkerWait', a, b))
        rows['slow' if r['iv'] > 20 else 'normal'].append(r)
    for k, v in rows.items():
        if not v:
            continue
        m = {f: statistics.mean(x[f] for x in v) for f in v[0]}
        print(f'{k:6s} n={len(v):4d} ' + '  '.join(f'{f}={m[f]:.2f}' for f in m))
