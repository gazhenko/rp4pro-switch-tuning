#!/usr/bin/env python3
"""aamp.py dump <file> | set <file> <list/obj/param path> <value> : AAMP v2 reader + in-place scalar editor.
Names resolved via CRC32 of strings in names.txt (one per line)."""
import sys, struct, zlib, os
NAMES = {}
nf = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'names.txt')
if os.path.exists(nf):
    for l in open(nf, errors='ignore'):
        l = l.rstrip('\n'); NAMES[zlib.crc32(l.encode())] = l
for i in range(200):
    for p in ('Param', 'Obj', 'Area', 'Cascade', 'param_', 'obj', 'area', 'cascade_', 'Light', 'Light_', 'Children', 'Child', 'Param_', 'AreaParam', 'Area_'):
        for s in (f'{p}{i}', f'{p}{i:02d}'): NAMES[zlib.crc32(s.encode())] = s
TYPES = ['bool','f32','int','vec2','vec3','vec4','color','str32','str64','curve1','curve2','curve3','curve4','bufint','buff32','str256','quat','u32','bufu32','bufbin','strref']
def nm(c): return NAMES.get(c, f'#{c:08x}')
def walk(d, cb):
    pio = 0x30 + struct.unpack('<I', d[0x14:0x18])[0]
    def plist(off, path):
        crc, a, b = struct.unpack('<III', d[off:off+12])
        lo, ln = (a & 0xFFFF)*4 + off, a >> 16; oo, on = (b & 0xFFFF)*4 + off, b >> 16
        path = path + [nm(crc)]
        for i in range(on):
            o = oo + i*8; ocrc, ob = struct.unpack('<II', d[o:o+8])
            po, pn = (ob & 0xFFFF)*4 + o, ob >> 16
            for j in range(pn):
                p = po + j*8; pcrc, pb = struct.unpack('<II', d[p:p+8])
                cb(path + [nm(ocrc), nm(pcrc)], TYPES[pb >> 24], (pb & 0xFFFFFF)*4 + p)
        for i in range(ln): plist(lo + i*12, path)
    plist(pio, [])
def val(d, t, o):
    if t == 'bool': return bool(struct.unpack('<I', d[o:o+4])[0])
    if t == 'f32': return round(struct.unpack('<f', d[o:o+4])[0], 4)
    if t in ('int',): return struct.unpack('<i', d[o:o+4])[0]
    if t == 'u32': return struct.unpack('<I', d[o:o+4])[0]
    if t in ('vec2','vec3','vec4','color','quat'):
        n = {'vec2':2,'vec3':3,'vec4':4,'color':4,'quat':4}[t]; return [round(x,3) for x in struct.unpack(f'<{n}f', d[o:o+4*n])]
    if t.startswith('str'): return d[o:o+64].split(b'\0')[0].decode(errors='replace')
    return '...'
if __name__ == '__main__':
    cmd, f = sys.argv[1], sys.argv[2]; d = bytearray(open(f, 'rb').read())
    if cmd == 'dump':
        walk(d, lambda p, t, o: print('/'.join(p[1:]), t, val(d, t, o)))
    elif cmd == 'set':
        target, v = sys.argv[3], sys.argv[4]; hits = []
        def cb(p, t, o):
            if '/'.join(p[1:]) == target or p[-1] == target and '/' not in target: hits.append((p, t, o))
        walk(d, cb)
        for p, t, o in hits:
            if t == 'bool': d[o:o+4] = struct.pack('<I', 1 if v.lower() in ('1','true') else 0)
            elif t == 'f32': d[o:o+4] = struct.pack('<f', float(v))
            elif t == 'int': d[o:o+4] = struct.pack('<i', int(v))
            elif t == 'u32': d[o:o+4] = struct.pack('<I', int(v))
            else: raise SystemExit(f'unsupported type {t}')
            print('set', '/'.join(p[1:]), t, '->', v)
        if not hits: raise SystemExit('no match: ' + target)
        open(f, 'wb').write(d)
