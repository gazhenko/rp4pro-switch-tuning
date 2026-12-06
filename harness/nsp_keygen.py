#!/usr/bin/env python3
# nsp_keygen.py <prod.keys> <device dir with .nsp files>
# For each NSP on the device (read over adb, headers only), report the highest master_key_XX its NCAs need
# and whether prod.keys has it. Uses header_key only; prints no key material.
import sys, struct, subprocess, shlex
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

keys = {}
for line in open(sys.argv[1]):
    if '=' in line:
        k, v = line.split('=', 1); keys[k.strip()] = v.strip()
hk = bytes.fromhex(keys['header_key'])
import re
have = sorted(int(k[11:], 16) for k in keys if re.fullmatch(r'master_key_[0-9a-fA-F]{2}', k))
top = max(have) if have else -1


def read(path, off, n):
    cmd = f"dd if={shlex.quote(path)} ibs=1 skip={off} count={n} 2>/dev/null"
    return subprocess.run(['adb', 'exec-out', cmd], capture_output=True).stdout


def nca_rev(raw):
    out = b''
    for s in range(2):
        d = Cipher(algorithms.AES(hk), modes.XTS(s.to_bytes(16, 'big'))).decryptor()
        out += d.update(raw[s * 0x200:(s + 1) * 0x200]) + d.finalize()
    if out[0x200:0x204] != b'NCA3':
        return None
    return max(max(out[0x206], out[0x220]) - 1, 0)


d = sys.argv[2].rstrip('/')
names = subprocess.run(['adb', 'shell', f'ls {shlex.quote(d)}'], capture_output=True, text=True).stdout.split('\n')
for name in sorted(n.strip() for n in names):
    if not name.endswith('.nsp') or name.startswith('._'):
        continue
    path = f'{d}/{name}'
    h = read(path, 0, 0x4000)
    if h[:4] != b'PFS0':
        print(f'{name}: not PFS0'); continue
    nfiles, strsz = struct.unpack_from('<II', h, 4)
    base = 0x10 + 0x18 * nfiles + strsz
    revs = []
    for i in range(nfiles):
        off, size, noff = struct.unpack_from('<QQI', h, 0x10 + 0x18 * i)
        fn = h[0x10 + 0x18 * nfiles + noff:].split(b'\0', 1)[0].decode(errors='replace')
        if fn.endswith('.nca'):
            r = nca_rev(read(path, base + off, 0x400))
            if r is not None:
                revs.append(r)
    need = max(revs) if revs else None
    ok = need is not None and need <= top
    print(f"{'OK ' if ok else 'MISSING'} needs master_key_{need:02x} ({len(revs)} NCAs)  {name}" if need is not None
          else f'?? no readable NCA  {name}')
print(f'prod.keys has master_key_00..{top:02x}')
