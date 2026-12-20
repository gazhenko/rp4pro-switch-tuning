#!/usr/bin/env python3
"""make_standalone.py SRC_INI GLOBAL_INI OUT_INI [DRIVER_ZIP]

Turn a promoted per-game profile (which leans on this device's global settings) into a standalone profile for a
fresh Eden RP4 install: the same 19 keys the BotW standalone profile bakes in are switched to per-game values
copied from the device's global config (a key the profile already sets per-game keeps its own value), and the
driver path optionally points at DRIVER_ZIP. Everything else in
SRC_INI is kept byte-for-byte."""
import re
import sys

KEYS = ["async_presentation", "backend", "barrier_feedback_loops", "cpu_accuracy", "cpu_backend", "dma_accuracy",
        "fast_gpu_time", "gpu_accuracy", "max_anisotropy", "resolution_setup", "speed_limit",
        "use_asynchronous_gpu_emulation", "use_asynchronous_shaders", "use_disk_shader_cache", "use_docked_mode",
        "use_multi_core", "use_speed_limit", "use_vsync", "use_vulkan_driver_pipeline_cache"]
DRV_DIR = "/storage/emulated/0/Android/data/dev.eden.eden_emulator.rp4/files/gpu_drivers/"


def main():
    src, glob, out = sys.argv[1:4]
    drv = sys.argv[4] if len(sys.argv) > 4 else None
    gvals = {}
    for line in open(glob, encoding="utf-8"):
        m = re.match(r"^([A-Za-z0-9_]+)=(.*)$", line.rstrip("\n"))
        if m and m.group(1) in KEYS and m.group(1) not in gvals:
            gvals[m.group(1)] = m.group(2)
    missing = [k for k in KEYS if k not in gvals]
    if missing:
        sys.exit(f"global config lacks {missing}")
    lines = open(src, encoding="utf-8").read().split("\n")
    out_lines, done, kept = [], set(), set()
    for line in lines:
        m = re.match(r"^([A-Za-z0-9_]+)\\use_global=(true|false)$", line)
        if m and m.group(1) in KEYS and m.group(2) == "false":
            done.add(m.group(1))  # the game already sets its own value: keep it
            kept.add(m.group(1))
            out_lines.append(line)
            continue
        if m and m.group(1) in KEYS:
            k = m.group(1)
            out_lines += [f"{k}\\use_global=false", f"{k}\\default=false", f"{k}={gvals[k]}"]
            done.add(k)
            continue
        m = re.match(r"^([A-Za-z0-9_]+)(\\default)?=", line)
        if m and m.group(1) in done and m.group(1) in KEYS and m.group(1) not in kept:
            continue  # drop the source's own default/value lines for a key already rewritten
        if drv and line.startswith("driver_path="):
            line = "driver_path=" + DRV_DIR + drv
        out_lines.append(line)
    missing = [k for k in KEYS if k not in done]
    if missing:
        sys.exit(f"source profile lacks use_global lines for {missing}")
    open(out, "w", encoding="utf-8").write("\n".join(out_lines))
    print(f"wrote {out}: {len(done) - len(kept)} keys baked, {len(kept)} already per-game"
          + (f", driver {drv}" if drv else ""))


if __name__ == "__main__":
    main()
