#!/usr/bin/env python3
# nca_keygen.py <prod.keys> <dir-with-ncas>: tally which master_key_XX each NCA needs (uses header_key only;
# prints no key material). Shows whether a firmware dump can be decrypted with a given prod.keys.
import sys, os, glob, collections
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
keys = {}
for line in open(sys.argv[1]):
    if '=' in line:
        k, v = line.split('=', 1); keys[k.strip()] = v.strip()
hk = bytes.fromhex(keys['header_key'])
def hdr(path):
    raw = open(path, 'rb').read(0x400)
    out = b''
    for s in range(2):
        d = Cipher(algorithms.AES(hk), modes.XTS(s.to_bytes(16, 'big'))).decryptor()
        out += d.update(raw[s*0x200:(s+1)*0x200]) + d.finalize()
    return out
cnt = collections.Counter(); mii = None
for f in glob.glob(os.path.join(sys.argv[2], '*.nca')):
    h = hdr(f)
    if h[0x200:0x204] != b'NCA3': cnt['bad-magic'] += 1; continue
    kg = max(h[0x206], h[0x220]); rev = max(kg - 1, 0)
    tid = int.from_bytes(h[0x210:0x218], 'little')
    cnt[f'master_key_{rev:02x}'] += 1
    if tid == 0x0100000000000802: mii = (os.path.basename(f), f'master_key_{rev:02x}', h[0x205])
print(dict(sorted(cnt.items()))); print('MiiModel:', mii)
