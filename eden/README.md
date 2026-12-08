# Eden RP4 build (side-by-side fork of Eden v0.2.1)

Owner decision (2026-12-08): build a modified Eden for emulator-side fixes once settings and driver levers were
exhausted. It installs as **`dev.eden.eden_emulator.rp4`** ("Eden RP4"), next to the official app; the official app
and its data are untouched.

Source: `git clone --filter=blob:none --branch v0.2.1 https://git.eden-emu.dev/eden-emu/eden.git eden-rp4`, branch
`rp4-tuning`. Changes:

1. `src/android/app/build.gradle.kts`: release builds get `applicationIdSuffix = ".rp4"` and the " RP4" name suffix.
2. BCn → ETC2/EAC transcoding (`apply_bc2etc.py`, `bc_transcode.{h,cpp}`, etcpak in `externals/etcpak`, BSD-3,
   github.com/wolfpld/etcpak @ 3d716e1). The G77 has no BC formats. Eden (stock driver) and PanVK (emulation)
   both expand BC textures to RGBA8/R8/RG8. That's 4–8x the memory of the original BC data, and LA's GPU is
   memory-starved (RESULTS.md). The fork re-encodes after Eden's decode to formats the GPU samples natively:
   BC1/2/3/7 → ETC2 RGBA8, BC4 → EAC R11, BC5 → EAC RG11. `debug.eden.bc2etc=0` turns it off.

Build (macOS host, JDK 21, Android SDK platform 36, build-tools 36, NDK 28.2.13676358, CMake 3.22.1, Homebrew
`pkgconf` and `glslang`): `eden/build_eden.sh` → `src/android/app/build/outputs/apk/mainline/release/`.
