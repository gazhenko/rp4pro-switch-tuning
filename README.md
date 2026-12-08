# RP4 Pro Switch emulation tuning

Hill-climbing Nintendo Switch emulation performance on a Retroid Pocket 4 Pro
(MediaTek Dimensity 1100, Mali-G77 MC9, 8 GB, stock Android 13, fw V1.0.0.164, bootloader locked)
running the Eden emulator (v0.2.1).

**Goals**
1. Super Mario 3D World + Bowser's Fury and Mario Kart 8 Deluxe fully playable at a 60 fps average.
2. Every Switch game on the device at 60 fps.
3. Resolution stays at 1.0x handheld (720p). No lowering the resolution to hit the target.

Live progress is in **[STATUS.md](STATUS.md)**, which is updated and pushed after each milestone and whenever work
pauses. The full experiment log is in **[RESULTS.md](RESULTS.md)**.

## Overall results so far (720p, handheld 1.0x)

| Title / scene | Eden defaults, stock Arm driver | Best emulator settings, stock driver | Tuned PanVK `rp4-g77-4t` |
|---|---|---|---|
| Super Mario 3D World, 1-1 gameplay | 25.2 (title screen, Standard perf mode) | 55.8 | **59.87–59.96** (p99 16.7 ms, every frame on vsync) |
| Super Mario 3D World, World 1 map | – | 48.9 | **59.89–59.92** |
| Bowser's Fury, opening area | 30 cap (game's handheld cap) | 33.3 (with our 60 fps patch) | **57.0–57.5** |
| Mario Kart 8 Deluxe | crashes at ~24 s | – | ⛔ blocked: firmware 18.1 needs `master_key_11`, which the current prod.keys lacks |

Library survey (15 titles; per-title detail in STATUS.md):
- ✅ **At 60:** Super Mario 3D World, ANIMAL WELL, Celeste, FINAL FANTASY IV, FINAL FANTASY VI, Sea of Stars, Stardew Valley.
- ⚠️ **Short of 60:** Bowser's Fury (~57). Little Kitty, Big City and Pokémon Brilliant Diamond are capped at 30 by the games themselves; BD has the GPU headroom for a 60 fps patch. Super Mario Bros. Wonder is CPU-bound in the emulator at ~34–44.
- ⛔ **Blocked:** Mario Kart 8 Deluxe (keys).
- ⏳ **Not tested yet:** The Alto Collection, Link's Awakening, Tinykin, Untitled Goose Game.

## What we did, in order

| Stage | What changed | Effect |
|---|---|---|
| 1. Emulator and device settings | Retroid High Performance mode, async GPU emulation, anisotropy off, async presentation, barrier feedback loops off | SM3DW 25 → 45–56 fps at 720p. Every other Eden setting tested made no difference (RESULTS.md, "~720p constraint") |
| 2. Docked mode / lower resolution | Docked 0.25x reached SM3DW 59.96 / BF 59.3 | Dropped once the 720p constraint was set |
| 3. Game patches | Exefs patch removing Bowser's Fury's 30 fps handheld cap (`patches/bf-handheld-60fps.pchtxt`); stage render-parameter mods | BF can run above 30 in handheld; the GPU became the limit |
| 4. Open driver port | Ported PanVK (Mesa's open Mali Vulkan driver, kbase build) to Eden's Android swapchain on this device: 4 fixes (`panvk/0001`) | PanVK boots and renders correctly, but is slower than stock at first |
| 5. G77 driver tuning (`rp4-g77-1`) | Set-0 UBO pushing, unchained tiler jobs, AFBC on storage targets, big-core pinning | SM3DW 1-1 **60.0** (stock 55.8), BF 47.4 (stock 33.3) |
| 6. JM job scheduling (`3g`–`3q`) | Barrier-aware ordering across the 3 job slots, compute on job slot 2, 4 tiler heaps, GPU-side semaphore waits | Map 54 → 59.9, BF 47 → 57–59.8 |
| 7. Correctness (`4o`, `4p`, `4r`) | Fixed a GPU hang (missing compute→graphics waits), an fd leak that froze presentation after ~9 min, and a push-descriptor overflow crash | Stable: FF IV hang repro 7/7 OK, 12-min soaks clean. BF settled at ~57.3 (3q's 59.8 depended on the race) |
| 8. Memory (`4t`) | Device-wide thread-local-storage buffer | GPU memory 2.5 GB → 0.9 GB, fps unchanged |

Things that did not help, so you don't need to retry them: VSync mode, DMA accuracy, fast GPU time, ASTC mode,
GPU unswizzle, CPU invalidation skip, the Eden "Optimized" build (no vendor boost), the MediaTek game-driver
package (an empty stub), ADPF hints, CPU spinners, and frag→frag dependency removal.

## Where things stand and what's next
- SM3DW runs locked to vsync at 720p; Bowser's Fury is the hardest open problem (~57 fps, limited by
  per-pass GPU submission latency rather than raw GPU throughput).
- Mario Kart 8 Deluxe needs a prod.keys dump that includes `master_key_11`.
- Remaining survey: four untested titles, then 60 fps patches for the 30-capped games.

## Repository layout
- `STATUS.md`: per-title status table, current driver build, "right now" line, dated log.
- `RESULTS.md`: experiment log, one row per run with the settings delta and numbers.
- `results/`: raw benchmark JSON, one file per run with every frame time (~300 runs).
- `shots/`: screenshots of each run, used to check rendering is correct.
- `configs/`: Eden `config.ini` snapshots for each best-known configuration (tokens redacted).
- `patches/`: game patches (`.pchtxt` exefs patches).
- `panvk/`: Mesa patches for the tuned PanVK driver and a README explaining each change and its runtime knob.
  `0003-rp4-g77-perf-cumulative.patch` is the full current driver.
- `harness/`: benchmark and automation scripts, run from a Mac with `adb`:
  - `bench.py <label> <seconds>`: frame times from SurfaceFlinger `--latency` for Eden's SurfaceView, plus CPU temperature.
  - `pad.sh`: injects controller input into the built-in pad (`/dev/input/event3`) via `sendevent`.
  - `launch.sh` / `title.sh`: launch a game in Eden from the SD card.
  - `run_sm3dw_play.sh`, `run_bf_bench.sh`: drive SM3DW / Bowser's Fury to the benchmark scene and bench it.
  - `setcfg.py`: edits Eden `config.ini` keys on the device (Eden must be stopped).
  - `nsp_keygen.py`, `nca_keygen.py`: report which `master_key_XX` each game or firmware file needs. They print no key material.
  - `stage_mod.sh`, `re/`: game data mod tooling.
- `tools/malicnt`: rootless Mali hardware-counter reader (`/dev/mali0`) plus a decoder.
- `tools/gtl`: 1 ms GPU-busy and per-thread CPU timeline (no root), aligned with SurfaceFlinger present times.
- `tools/stockpin`: pass-through Vulkan HAL shim that runs the stock Arm driver with Eden's threads pinned to big cores.

## Method
1. Force-stop Eden, apply one change (setting, patch or driver build), launch the game and drive it to the
   benchmark scene with `pad.sh`.
2. Let shaders settle, then run `bench.py` for a fixed 30 s window of gameplay.
3. Keep the change if the fps average improves and the screenshot shows correct rendering; otherwise revert.
   Driver builds are also run through hang and soak tests (FF IV opening, 12-min FF VI soak).

No game data, keys, firmware or saves are stored in this repository.
