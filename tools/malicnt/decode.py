#!/usr/bin/env python3
"""decode.py <capture.bin> [<capture2.bin> ...] [--frames N ...]
Decodes malicnt captures for Mali-G77 (hwcnt v5 legacy layout): blocks of 64 x u32.
Block order (JM kbase): front-end, tiler, memory-system (one per L2 slice), shader cores
(one per bit up to the highest present core; absent cores read zero). Block types are
identified from the layout: block 0 = FE, block 1 = tiler, then memsys blocks until the first
block whose shader-core counters are populated. Counter indices from Mesa's Arm database
(src/panfrost/perf/database/hardwarelayout/Mali-G77.xml).
"""
import struct, sys

FE = {'GPU_ACTIVE': 6, 'JS0_ACTIVE': 10, 'JS0_JOBS': 8, 'JS1_ACTIVE': 18, 'JS1_JOBS': 16,
      'JS0_WAIT_FLUSH': 11, 'JS0_WAIT_READ': 12, 'JS0_WAIT_ISSUE': 13, 'JS0_WAIT_DEPEND': 14,
      'JS0_WAIT_FINISH': 15, 'JS1_WAIT_DEPEND': 22, 'JS1_WAIT_FINISH': 23, 'JS2_JOBS': 24, 'JS2_ACTIVE': 26,
      'CACHE_FLUSH': 63}
TILER = {'TILER_ACTIVE': 4, 'TRIANGLES': 6, 'PRIM_VISIBLE': 11, 'PRIM_CULLED': 12,
         'PRIM_CLIPPED': 13, 'IDVS_POS_SHAD_REQ': 21, 'IDVS_VAR_SHAD_REQ': 37,
         'VCACHE_HIT': 26, 'VCACHE_MISS': 27}
MEM = {'L2_EXT_READ_BEATS': 32, 'L2_EXT_WRITE_BEATS': 47, 'L2_ANY_LOOKUP': 25,
       'L2_EXT_READ': 29, 'L2_EXT_WRITE': 42}
SC = {'FRAG_ACTIVE': 4, 'FRAG_PRIMITIVES_OUT': 5, 'FRAG_WARPS': 9, 'FRAG_QUADS_RAST': 11,
      'FRAG_QUADS_EZS_KILL': 14, 'FRAG_FPK_ACTIVE': 7, 'FRAG_TRANS_ELIM': 19, 'FRAG_PTILES': 18,
      'COMPUTE_ACTIVE': 22, 'COMPUTE_WARPS': 24, 'EXEC_CORE_ACTIVE': 26, 'EXEC_INSTR_FMA': 27,
      'EXEC_INSTR_CVT': 28, 'EXEC_INSTR_SFU': 29, 'EXEC_INSTR_DIVERGED': 31,
      'EXEC_ICACHE_MISS': 32, 'EXEC_STARVE_ARITH': 33, 'TEX_FILT_NUM_OPERATIONS': 39,
      'TEX_MSGI_NUM_FLITS': 35, 'LS_MEM_READ_FULL': 44, 'LS_MEM_READ_SHORT': 45,
      'LS_MEM_WRITE_FULL': 46, 'LS_MEM_WRITE_SHORT': 47, 'VARY_INSTR': 49, 'ATTR_INSTR': 52,
      'BEATS_RD_TEX_EXT': 59, 'BEATS_WR_TIB': 62, 'BEATS_RD_LSC_EXT': 57, 'CALL_BLEND_SHADER': 34}


def load(path):
    with open(path, 'rb') as capture:
        d = capture.read()
    off = 0; recs = []
    while off < len(d):
        ts, n = struct.unpack_from('<QI', d, off); off += 12
        if not n or n % 256 or off + n > len(d):
            raise ValueError('Invalid counter block length')
        blocks = [struct.unpack_from('<64I', d, off + 256 * b) for b in range(n // 256)]
        recs.append((ts, blocks)); off += n
    return recs


def summarize(path):
    return summarize_samples(load(path))


def summarize_samples(recs):
    if not recs or len(recs[0][1]) < 2 or any(len(r[1]) != len(recs[0][1]) for r in recs):
        raise ValueError('Empty or inconsistent hardware counter layout')
    nb = len(recs[0][1])
    tot = [[sum(r[1][b][i] for r in recs) for i in range(64)] for b in range(nb)]
    # shader-core blocks: EXEC_CORE_ACTIVE or FRAG_ACTIVE populated; memsys: L2 lookups populated
    sc_idx = [b for b in range(2, nb) if tot[b][SC['EXEC_CORE_ACTIVE']] and tot[b][SC['FRAG_WARPS']]]
    mem_idx = [b for b in range(2, nb) if b not in sc_idx and tot[b][MEM['L2_ANY_LOOKUP']]]
    out = {'blocks': nb, 'sc_blocks': len(sc_idx), 'mem_blocks': len(mem_idx)}
    for k, i in FE.items(): out[k] = tot[0][i]
    for k, i in TILER.items(): out[k] = tot[1][i]
    for k, i in MEM.items(): out[k] = sum(tot[b][i] for b in mem_idx)
    for k, i in SC.items(): out[k] = sum(tot[b][i] for b in sc_idx)
    out['_sc_cores'] = len(sc_idx)
    return out


def main():
    args = sys.argv[1:]; frames = []
    if '--frames' in args:
        k = args.index('--frames'); frames = [float(x) for x in args[k + 1:]]; args = args[:k]
    res = [summarize(p) for p in args]
    keys = list(res[0].keys())
    hdr = 'counter'.ljust(26) + ''.join(p.split('/')[-1][:18].rjust(20) for p in args)
    print(hdr)
    for k in keys:
        row = k.ljust(26)
        for j, r in enumerate(res):
            v = r[k]
            if frames and not k.startswith('_') and k not in ('blocks', 'sc_blocks', 'mem_blocks'):
                v = v / frames[j]
            row += (f'{v:,.0f}').rjust(20)
        print(row)
    if frames: print('(values per frame)')
    for j, r in enumerate(res):
        ga = r['GPU_ACTIVE']; cores = max(r['_sc_cores'], 1)
        instr = r['EXEC_INSTR_FMA'] + r['EXEC_INSTR_CVT'] + r['EXEC_INSTR_SFU']
        print(f"{args[j]}: JS0(frag)/GPU {r['JS0_ACTIVE']/ga:.2f}  JS1(vtx/comp)/GPU {r['JS1_ACTIVE']/ga:.2f}  JS2(comp)/GPU {r['JS2_ACTIVE']/ga:.2f}"
              f"  tiler/GPU {r['TILER_ACTIVE']/ga:.2f}  core-exec/(GPU*cores) {r['EXEC_CORE_ACTIVE']/(ga*cores):.2f}"
              f"  arith-instr/exec-cycle {instr/max(r['EXEC_CORE_ACTIVE'],1):.2f}"
              f"  ext RD+WR bytes {(r['L2_EXT_READ_BEATS']+r['L2_EXT_WRITE_BEATS'])*16/1e6:,.0f} MB")


if __name__ == '__main__':
    main()
