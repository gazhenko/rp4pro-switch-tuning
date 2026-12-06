#!/usr/bin/env python3
"""sarc.py list|extract <file.szs|file.sarc> [outdir] : Yaz0 + SARC (little/big endian) reader/extractor."""
import sys, os, struct
def yaz0(d):
    if d[:4] != b'Yaz0': return d
    size = struct.unpack('>I', d[4:8])[0]; out = bytearray(size); s = 16; o = 0
    while o < size:
        code = d[s]; s += 1
        for b in range(8):
            if o >= size: break
            if code & 0x80: out[o] = d[s]; o += 1; s += 1
            else:
                b1, b2 = d[s], d[s+1]; s += 2
                dist = ((b1 & 0xF) << 8 | b2) + 1; n = b1 >> 4
                if n == 0: n = d[s] + 0x12; s += 1
                else: n += 2
                for _ in range(n): out[o] = out[o - dist]; o += 1
            code <<= 1
    return bytes(out)
def sarc(d):
    assert d[:4] == b'SARC', d[:4]
    e = '<' if d[6:8] == b'\xff\xfe' else '>'
    hdr_len, bom, fsize, data_off = struct.unpack(e+'HHII', d[4:16])
    sfat = 0x14; nodes = struct.unpack(e+'H', d[sfat+6:sfat+8])[0]
    sfnt = sfat + 0xC + nodes*0x10; names = sfnt + 8; res = []
    for i in range(nodes):
        h, attr, st, en = struct.unpack(e+'IIII', d[sfat+0xC+i*0x10: sfat+0x1C+i*0x10])
        name = d[names + (attr & 0xFFFF)*4:].split(b'\0')[0].decode() if attr & 0x01000000 else f'{h:08x}'
        res.append((name, d[data_off+st:data_off+en]))
    return res
if __name__ == '__main__':
    cmd, f = sys.argv[1], sys.argv[2]
    files = sarc(yaz0(open(f, 'rb').read()))
    for n, b in files:
        if cmd == 'list': print(f'{len(b):9d} {b[:4]!r:12} {n}')
        else:
            p = os.path.join(sys.argv[3], n); os.makedirs(os.path.dirname(p) or '.', exist_ok=True); open(p, 'wb').write(b)
