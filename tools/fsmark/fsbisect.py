# fsbisect.py: automated bisection of MK8D fragment shaders with PanVK 6n fsmark lists.
# Phase 1: find "full" shaders (marking them makes >90% of intro5 magenta). Phase 2: with those excluded,
# find shaders whose marking makes the kart region >50% magenta. Results + log in $S/bisect/.
import subprocess, sys, os, json, numpy as np
S = os.path.dirname(os.path.abspath(__file__)); B = f"{S}/bisect"; os.makedirs(B, exist_ok=True)
SH = os.path.expanduser("~/Developer/rp4pro-switch-tuning/shots")
allh = [l.strip() for l in open(f"{S}/fs-boot.txt") if l.strip()]
state_f = f"{B}/state.json"
state = json.load(open(state_f)) if os.path.exists(state_f) else {"runs": {}, "full": [], "kart": []}
def save(): json.dump(state, open(state_f, "w"), indent=1)
def log(*a):
    print(*a, flush=True); open(f"{B}/log.txt", "a").write(" ".join(map(str, a)) + "\n")
def frac(png):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", png, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    if len(b) < 800 * 449 * 3: return None
    f = np.frombuffer(b, np.uint8).reshape(449, 800, 3)[20:].astype(int)
    m = (f[..., 0] > 200) & (f[..., 1] < 70) & (f[..., 2] > 200)
    k = m[240:370, 330:470]
    return float(m.mean()), float(k.mean())
def run(hs):
    key = ",".join(sorted(hs))[:2000] + f"#{len(hs)}"
    if key in state["runs"]: return state["runs"][key]
    n = len(state["runs"]); lab = f"bs{n:03d}"
    open(f"{S}/list-cur.txt", "w").write("\n".join(hs) + "\n")
    subprocess.run(["bash", f"{S}/mk8d_list.sh", lab, f"{S}/list-cur.txt"], capture_output=True)
    r = frac(f"{SH}/mk8d-{lab}-intro5.png")
    ok = subprocess.run(["adb", "shell", "ls", "/dev/null"], capture_output=True).returncode == 0
    state["runs"][key] = r; save(); log(lab, len(hs), r)
    return r
def find(hs, pred, out):
    r = run(hs)
    if r is None: log("no frame for", len(hs), "retrying once"); state["runs"].pop(next(reversed(state["runs"]))); r = run(hs)
    if r is None or not pred(r): return
    if len(hs) == 1:
        if hs[0] not in state[out]: state[out].append(hs[0]); save(); log("FOUND", out, hs[0])
        return
    h = len(hs) // 2
    find(hs[:h], pred, out); find(hs[h:], pred, out)
find(allh, lambda r: r[0] > 0.9, "full")
log("phase1 full:", state["full"])
rest = [h for h in allh if h not in state["full"]]
find(rest, lambda r: r[1] > 0.1, "kart")
log("phase2 kart:", state["kart"])
