#!/usr/bin/env python3
"""pgcfg.py <TID> [Section.]key=value ... : set keys in a game's per-game ini on the device (Eden RP4 app).
pgcfg.py <TID> --global [Section.]key ... : put keys back to use_global=true.
pgcfg.py <TID> --pull : copy the device's per-game ini to configs/per-game-rp4/<TID>.ini.
Section defaults to Renderer. Values are written with use_global=false and default=false: with default=true
Eden ignores the stored value. Stops Eden first (it rewrites the per-game ini when a game starts and exits)."""
import os, subprocess, sys, tempfile
PKG = os.environ.get("EDEN_PKG", "dev.eden.eden_emulator.rp4")
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def adb(*a):
    return subprocess.run(["adb", *a], check=True, capture_output=True, text=True).stdout


tid = sys.argv[1].upper()
remote = f"/sdcard/Android/data/{PKG}/files/config/custom/{tid}.ini"
adb("shell", "am force-stop dev.eden.eden_emulator; am force-stop dev.eden.eden_emulator.rp4")
# A game without a per-game ini yet gets a new one holding only the keys set here.
lines = adb("shell", f"cat {remote} 2>/dev/null || true").splitlines()
args = sys.argv[2:]
if args and args[0] == "--pull":
    open(f"{REPO}/configs/per-game-rp4/{tid}.ini", "w").write("\n".join(lines) + "\n")
    sys.exit()
to_global = bool(args) and args[0] == "--global"
if to_global:
    args = args[1:]
for a in args:
    k, _, v = a.partition("=")
    sec = "Renderer"
    if "." in k:
        sec, k = k.split(".", 1)
    lines = [l for l in lines if not (l.startswith(k + "=") or l.startswith(k + "\\"))]
    if f"[{sec}]" not in lines:
        lines += ["", f"[{sec}]"]
    i = lines.index(f"[{sec}]") + 1
    lines[i:i] = [f"{k}\\use_global=true"] if to_global else [f"{k}\\use_global=false", f"{k}\\default=false", f"{k}={v}"]
with tempfile.NamedTemporaryFile("w", delete=False) as f:
    f.write("\n".join(lines) + "\n")
adb("push", f.name, remote)
# The app writes through ext_data_rw when a game starts or exits.
adb("shell", f"chmod 664 {remote}")
os.unlink(f.name)
print(tid, "global" if to_global else "set", args)
