# RP4 Pro Switch emulation tuning

Hill-climbing Switch emulation performance on a Retroid Pocket 4 Pro
(MediaTek Dimensity 1100, Mali-G77 MC9, 8 GB, stock Android 13, fw V1.0.0.164).

**Goal:** Super Mario 3D World + Bowser's Fury and Mario Kart 8 Deluxe fully playable at a 60 fps average.

## Layout
- `harness/`: benchmark and automation scripts (run from a Mac with `adb`)
  - `bench.py <label> <seconds>`: frame times from SurfaceFlinger `--latency` for Eden's SurfaceView, plus CPU temperature
  - `pad.sh`: injects controller input into the built-in pad (`/dev/input/event3`) via `sendevent`
  - `launch.sh "<file.nsp>"`: launches a game in Eden from the SD card's `Games/roms/switch`
  - `shot.sh <name>`: screenshot
  - `setcfg.py`: edits Eden `config.ini` keys on the device (Eden must be stopped)
- `configs/`: Eden config snapshots (`eden-config-*.ini`)
- `results/`: raw benchmark JSON (one file per run, includes every frame time)
- `RESULTS.md`: experiment log, one row per run with the settings delta

## Method
1. Force-stop Eden, apply one settings delta, launch the game, drive it to the benchmark scene with `pad.sh`.
2. Wait for shaders to settle, then `bench.py` for a fixed window.
3. Keep the change if fps avg improves without breaking rendering (checked by screenshot), otherwise revert.
