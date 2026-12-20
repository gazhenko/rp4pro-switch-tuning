#!/usr/bin/env python3
"""scr.py [PNG ...] : classify Metroid Prime Remastered screens by comparing crops against reference shots.
With no PNG args, grabs a fresh adb screenshot. Prints 'STATE dist...' per image.
States: mainmenu (MAIN MENU header, PLAY highlighted), slot2 (Select Save Slot, slot 2 highlighted),
slots (Select Save Slot, other highlight), ingame (combat/morph HUD), unknown."""
import subprocess, sys, os, tempfile
W = os.path.dirname(os.path.abspath(__file__))
# crops in 800x450 coordinates: (x, y, w, h)
FEATS = {
    'mainmenu': ('mainmenu.png', [(60, 205, 160, 30), (57, 250, 165, 34)]),
    'slot2':    ('slot2.png',    [(60, 80, 210, 26), (62, 200, 200, 40)]),
    'slots':    ('slot2.png',    [(60, 80, 210, 26)]),
    'ingame':   ('ingame.png',   [(300, 15, 200, 20), (680, 360, 60, 50), (60, 340, 90, 70)]),
}
_img = {}
def load(png):
    if png not in _img:
        _img[png] = subprocess.run(['ffmpeg', '-v', 'error', '-i', png, '-vf', 'scale=200:112:flags=area',
                                    '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    return _img[png]
def crop(png, box):
    # 200x112 image = 800x450 / 4
    x, y, w, h = (v // 4 for v in box)
    d = load(png); out = []
    for yy in range(y, y + h):
        o = (yy * 200 + x) * 3
        out.extend(d[o:o + w * 3])
    return out
def dist(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)
_ref = {}
def score(png, state):
    refname, boxes = FEATS[state]
    r = os.path.join(W, 'ref', refname)
    return max(dist(crop(png, bx), _ref.setdefault((r, bx), crop(r, bx))) for bx in boxes)
def classify(png):
    s = {k: score(png, k) for k in FEATS}
    st = 'unknown'
    if s['ingame'] < 22: st = 'ingame'
    elif s['slot2'] < 10: st = 'slot2'
    elif s['slots'] < 10: st = 'slots'
    elif s['mainmenu'] < 15: st = 'mainmenu'
    return st, s
if __name__ == '__main__':
    pngs = sys.argv[1:]
    if not pngs:
        fd, p = tempfile.mkstemp(suffix='.png'); os.close(fd)
        with open(p, 'wb') as f: f.write(subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True, check=True).stdout)
        pngs = [p]
    for p in pngs:
        st, s = classify(p)
        print(st, ' '.join(f"{k}={v:.1f}" for k, v in s.items()), os.path.basename(p) if len(pngs) > 1 else '')
