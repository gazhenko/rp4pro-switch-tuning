#!/usr/bin/env python3
"""symbolize.py <prof.txt> <lib basename>=<local elf> ... [--top N] [--thread NAME] [--callers TEXT [--depth N]]
Symbolizes a PANVK_PROF capture (driver in-process sampler, see panvk/README.md). Needs llvm-readelf and
llvm-symbolizer on PATH. Prints self-time by function (pc), inclusive time (any frame), and per-library split.
--callers TEXT also prints, per thread, the call chains above the first frame whose name contains TEXT
(DEPTH frames, default 4), with the share of the thread's samples each chain holds."""
import sys, re, subprocess, collections, os
args = sys.argv[1:]; top = 40; thread = None
if '--top' in args: i = args.index('--top'); top = int(args[i + 1]); del args[i:i + 2]
if '--thread' in args: i = args.index('--thread'); thread = args[i + 1]; del args[i:i + 2]
callers = None; depth = 4
if '--callers' in args: i = args.index('--callers'); callers = args[i + 1]; del args[i:i + 2]
if '--depth' in args: i = args.index('--depth'); depth = int(args[i + 1]); del args[i:i + 2]
prof = args[0]; elfs = dict(a.split('=', 1) for a in args[1:])
maps = []; tnames = {}; samples = []
for l in open(prof, errors='replace'):
    if l.startswith('T '): _, tid, name = l.split(None, 2); tnames[int(tid)] = name.strip()
    elif l.startswith('M '):
        f = l[2:].split(None, 5)
        lo, hi = (int(x, 16) for x in f[0].split('-'))
        maps.append((lo, hi, f[1], int(f[2], 16), f[5].strip() if len(f) > 5 else ''))
    elif l.startswith('S '):
        f = l.split(); samples.append((int(f[1]), [int(x, 16) for x in f[2:]]))
maps.sort()
import bisect
starts = [m[0] for m in maps]
def find(a):
    i = bisect.bisect_right(starts, a) - 1
    if i >= 0 and maps[i][0] <= a < maps[i][1]: return maps[i]
loads = {}
def phdrs(elf):
    if elf not in loads:
        out = subprocess.run(['llvm-readelf', '-lW', elf], capture_output=True, text=True).stdout
        L = []
        for l in out.splitlines():
            f = l.split()
            if f and f[0] == 'LOAD': L.append((int(f[1], 16), int(f[2], 16), int(f[4], 16)))  # off, vaddr, filesz
        loads[elf] = L
    return loads[elf]
def resolve(a):
    m = find(a)
    if not m: return ('?', None)
    base = os.path.basename(m[4].replace(' (deleted)', ''))
    off = a - m[0] + m[3]
    elf = elfs.get(base)
    if not elf: return (base or m[4] or 'anon', None)
    for po, pv, fs in phdrs(elf):
        if po <= off < po + fs: return (base, pv + off - po)
    return (base, None)
# collect addresses per lib
want = collections.defaultdict(set); res = {}
for tid, st in samples:
    for k, a in enumerate(st):
        lib, va = resolve(a if k == 0 else a - 4)
        res[(a, k == 0)] = (lib, va)
        if va is not None: want[lib].add(va)
names = {}
for lib, vas in want.items():
    vas = sorted(vas)
    inp = '\n'.join('0x%x' % v for v in vas)
    out = subprocess.run(['llvm-symbolizer', '--obj=' + elfs[lib], '--functions=linkage', '--no-inlines', '--demangle', '--output-style=GNU'],
                         input=inp, capture_output=True, text=True).stdout.split('\n')
    # GNU style: function\nfile:line per address
    for i, v in enumerate(vas):
        fn = out[2 * i] if 2 * i < len(out) else '??'
        names[(lib, v)] = fn
def name(a, leaf):
    lib, va = res[(a, leaf)]
    if va is None: return lib
    fn = names.get((lib, va), '??')
    fn = re.sub(r'\(.*', '', fn)[:90]
    return '%s!%s' % (lib.replace('.so', ''), fn)
by_thread = collections.defaultdict(list)
for tid, st in samples: by_thread[tnames.get(tid, str(tid))].append(st)
for tn, sts in sorted(by_thread.items(), key=lambda x: -len(x[1])):
    if thread and not tn.startswith(thread): continue
    n = len(sts); print('\n=== %s: %d samples' % (tn, n))
    selfc = collections.Counter(name(st[0], True) for st in sts)
    libc = collections.Counter(name(st[0], True).split('!')[0] for st in sts)
    print('  by library (self):', ', '.join('%s %.0f%%' % (k, 100 * v / n) for k, v in libc.most_common(8)))
    print('  self:')
    for k, v in selfc.most_common(top): print('   %5.1f%%  %s' % (100 * v / n, k))
    inc = collections.Counter()
    for st in sts:
        seen = set(name(a, k == 0) for k, a in enumerate(st))
        for s in seen: inc[s] += 1
    print('  inclusive:')
    for k, v in inc.most_common(top): print('   %5.1f%%  %s' % (100 * v / n, k))
    # samples whose pc is in libc (syscalls, memcpy, locks): attribute to the first caller outside libc
    lc = collections.Counter()
    for st in sts:
        if not name(st[0], True).startswith('libc'): continue
        for k, a in enumerate(st[1:], 1):
            nm = name(a, False)
            if not nm.startswith('libc'): lc[nm] += 1; break
        else: lc['(libc only)'] += 1
    if lc:
        print('  libc self-time by first non-libc caller:')
        for k, v in lc.most_common(top): print('   %5.1f%%  %s' % (100 * v / n, k))
    if callers:
        ch = collections.Counter()
        for st in sts:
            nm = [name(a, k == 0) for k, a in enumerate(st)]
            hit = next((k for k, x in enumerate(nm) if callers in x), None)
            if hit is not None: ch[' <- '.join(nm[hit:hit + 1 + depth])] += 1
        if ch:
            print('  call chains from %s (%.1f%% of samples):' % (callers, 100 * sum(ch.values()) / n))
            for k, v in ch.most_common(top): print('   %5.1f%%  %s' % (100 * v / n, k))
