# magenta.py <video> [fps]: per sampled frame, fraction of saturated magenta/blue pixels (R,B high, G low), skipping the top 30 px (overlay text).
import sys, subprocess, numpy as np
v = sys.argv[1]; fps = sys.argv[2] if len(sys.argv) > 2 else None; W, H = 444, 250
vf = (f"fps={fps}," if fps else "") + f"scale={W}:{H}"
p = subprocess.Popen(["ffmpeg","-v","error","-i",v] + ([] if fps else ["-fps_mode","passthrough"]) + ["-vf",vf,"-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
n = W*H*3; i = 0; hits = []
while True:
    b = p.stdout.read(n)
    if len(b) < n: break
    f = np.frombuffer(b, np.uint8).reshape(H, W, 3)[12:].astype(np.int16)
    r, g, bl = f[...,0], f[...,1], f[...,2]
    m = ((bl > 150) & (g < 60) & ((r > 150) | (r < 60)) & (bl - g > 120)).mean()
    if m > 0.002: hits.append((i, m))
    i += 1
print("frames", i, "hits", len(hits))
for k, m in hits[:400]: print(k, f"{m*100:.2f}%")
