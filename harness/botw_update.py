#!/usr/bin/env python3
"""upd.py on|off|show : enable/disable the BotW 'Update' add-on in Eden RP4's global config.ini (targeted edit).
upd.py pg key=value ... : set keys in BotW's per-game ini [Renderer] section (creates key with use_global=false).
upd.py pgdel key ... : remove keys from the per-game ini (back to global).
Stops Eden first. Keeps a one-time backup of config.ini in ~/Developer/rp4-save-backups."""
import os, subprocess, sys, tempfile
PKG = "dev.eden.eden_emulator.rp4"
BASE = f"/sdcard/Android/data/{PKG}/files/config"
CFG = f"{BASE}/config.ini"
PG = f"{BASE}/custom/01007EF00011E000.ini"
TID = "72197163296350208"
HERE = os.path.dirname(os.path.abspath(__file__))


def adb(*a):
    return subprocess.run(["adb", *a], check=True, capture_output=True, text=True).stdout


def push(lines, remote):
    with tempfile.NamedTemporaryFile("w", delete=False) as f:
        f.write("\n".join(lines) + "\n")
    adb("push", f.name, remote)
    os.unlink(f.name)
    adb("shell", f"chmod 664 {remote}")


adb("shell", "am force-stop dev.eden.eden_emulator; am force-stop dev.eden.eden_emulator.rp4")
mode = sys.argv[1]
if mode in ("on", "off", "show"):
    text = adb("shell", f"cat {CFG}")
    bak = os.path.expanduser("~/Developer/rp4-save-backups/rp4-config.ini.bak0")
    if not os.path.exists(bak):
        open(bak, "w").write(text)
    lines = text.splitlines()
    n = None
    for l in lines:
        if l.endswith(f"\\title_id={TID}"):
            n = l.split("\\", 1)[0]
    if n is None:
        sys.exit("BotW entry not found in [DisabledAddOns]")
    pre = f"{n}\\disabled\\"
    cur = [l for l in lines if l.startswith(pre)]
    if mode == "show":
        print("\n".join(cur))
        sys.exit()
    out = []
    for l in lines:
        if l.startswith(pre):
            continue
        out.append(l)
        if l == f"{n}\\title_id={TID}":
            if mode == "off":
                out += [f"{pre}1\\d\\default=false", f"{pre}1\\d=Update", f"{pre}size=1"]
            else:
                out += [f"{pre}size=0"]
    push(out, CFG)
    print("update", mode)
elif mode in ("pg", "pgdel"):
    lines = adb("shell", f"cat {PG}").splitlines()
    sec = "Renderer"
    for a in sys.argv[2:]:
        k, _, v = a.partition("=")
        if "." in k:
            sec, k = k.split(".", 1)
        lines = [l for l in lines if not (l.startswith(k + "=") or l.startswith(k + "\\"))]
        if mode == "pg":
            i = lines.index(f"[{sec}]")
            lines[i + 1:i + 1] = [f"{k}\\use_global=false", f"{k}\\default=false", f"{k}={v}"]
        else:
            i = lines.index(f"[{sec}]")
            lines[i + 1:i + 1] = [f"{k}\\use_global=true"]
    push(lines, PG)
    print(mode, sys.argv[2:])
