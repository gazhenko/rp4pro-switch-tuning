#!/usr/bin/env python3
"""Edit Eden config.ini on the device: setcfg.py Section.key=value [...]
Also: --show Section.key ..., --snapshot <name> (save copy to configs/).
Force-stops Eden first (Eden rewrites config.ini on exit)."""
import os, subprocess, sys, tempfile
PKG = os.environ.get("EDEN_PKG", "dev.eden.eden_emulator")
REMOTE = f"/sdcard/Android/data/{PKG}/files/config/config.ini"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def adb(*a): return subprocess.run(["adb", *a], check=True, capture_output=True, text=True).stdout
adb("shell", "am force-stop dev.eden.eden_emulator; am force-stop dev.eden.eden_emulator.rp4; am force-stop com.miHoYo.Yuanshen")  # only one Eden may run at a time
lines = adb("shell", f"cat {REMOTE}").splitlines()
args = sys.argv[1:]
if args and args[0] == "--snapshot":
    red = [("eden_token=<redacted>" if l.startswith("eden_token=") else l) for l in lines]  # never commit the web token
    open(f"{REPO}/configs/eden-config-{args[1]}.ini", "w").write("\n".join(red) + "\n"); sys.exit()
show = args and args[0] == "--show"
if show: args = args[1:]
sec = None; idx = {}
for i, l in enumerate(lines):
    if l.startswith("["): sec = l[1:-1]
    elif "=" in l: idx[(sec, l.split("=", 1)[0])] = i
for a in args:
    k, _, v = a.partition("=")
    s, key = k.split(".", 1)
    if (s, key) not in idx: sys.exit(f"unknown key {k}")
    if show: print(lines[idx[(s, key)]]); continue
    lines[idx[(s, key)]] = f"{key}={v}"
    if (s, key + "\\default") in idx: lines[idx[(s, key + "\\default")]] = f"{key}\\default=false"
    print("set", k, "=", v)
if not show:
    with tempfile.NamedTemporaryFile("w", delete=False) as f: f.write("\n".join(lines) + "\n")
    adb("push", f.name, REMOTE); os.unlink(f.name)
    # adb push leaves the file shell-owned 644: Eden (group ext_data_rw) could then no longer save settings.
    adb("shell", f"chmod 664 {REMOTE}")
