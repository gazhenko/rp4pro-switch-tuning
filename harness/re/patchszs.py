#!/usr/bin/env python3
"""patchszs.py <in.szs> <out.szs> <member-glob>::<aamp-param-path-or-name>=<value> ...
Edits scalar AAMP params inside SARC members in place (sizes unchanged) and writes a valid Yaz0
(literal-only encoding, so no compressor is needed). Prints every change."""
import sys, struct, fnmatch, aamp, sarc as S
def yaz0_store(b):
    out = bytearray(b'Yaz0' + struct.pack('>I', len(b)) + b'\0'*8)
    for i in range(0, len(b), 8):
        chunk = b[i:i+8]; out.append(0xFF); out += chunk
    return bytes(out)
def members(d):
    e = '<' if d[6:8] == b'\xff\xfe' else '>'
    data_off = struct.unpack(e+'I', d[12:16])[0]; sfat = 0x14
    n = struct.unpack(e+'H', d[sfat+6:sfat+8])[0]; names = sfat + 0xC + n*0x10 + 8; res = []
    for i in range(n):
        h, attr, st, en = struct.unpack(e+'IIII', d[sfat+0xC+i*0x10: sfat+0x1C+i*0x10])
        name = d[names + (attr & 0xFFFF)*4:].split(b'\0')[0].decode()
        res.append((name, data_off+st, data_off+en))
    return res
src, dst, edits = sys.argv[1], sys.argv[2], sys.argv[3:]
d = bytearray(S.yaz0(open(src, 'rb').read())); mem = members(d); total = 0
for ed in edits:
    mg, rest = ed.split('::'); path, val = rest.rsplit('=', 1)
    for name, st, en in mem:
        if not fnmatch.fnmatch(name, mg): continue
        sub = bytearray(d[st:en]); hits = []
        def cb(p, t, o):
            if '/'.join(p[1:]) == path or ('/' not in path and p[-1] == path): hits.append((p, t, o))
        aamp.walk(sub, cb)
        for p, t, o in hits:
            if t == 'bool': sub[o:o+4] = struct.pack('<I', 1 if val.lower() in ('1','true') else 0)
            elif t == 'f32': sub[o:o+4] = struct.pack('<f', float(val))
            elif t == 'int': sub[o:o+4] = struct.pack('<i', int(val))
            elif t in ('vec2','vec3','vec4','color','quat'):
                vals = [float(x) for x in val.split(',')]; sub[o:o+4*len(vals)] = struct.pack(f'<{len(vals)}f', *vals)
            else: raise SystemExit(f'unsupported {t}')
            total += 1
        if hits: print(f'{name}: {path}={val} x{len(hits)}')
        d[st:en] = sub
open(dst, 'wb').write(yaz0_store(bytes(d))); print('changes', total, '->', dst)
