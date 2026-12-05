# Results log

Device: RP4 Pro, Android 13, fw V1.0.0.164. Emulator: Eden v0.2.1, stock Arm Mali Vulkan driver (32.1.0) unless noted.
Metric: display-presented frames from SurfaceFlinger (`bench.py`), 35–40 s windows after shaders settle. Panel is 60 Hz.
Raw data (every frame time) in `results/`, screenshots of each run in `shots/`.

## Device settings
| Setting | Stock | Tuned | How |
|---|---|---|---|
| Performance mode (quick settings) | Standard | **High Performance** | `settings put system performance_mode 2` (tile also sets `fan_mode=5`) |
| Fan | Off (`fan_mode=0`) | auto via High Performance (`fan_mode=5`) | |

High Performance also pins the GPU DVFS floor (`/sys/kernel/ged/hal/custom_boost_gpu_freq` 24 → 0, top OPP).

## Super Mario 3D World + Bowser's Fury (v1.0 base)
| # | Scene | Change vs previous | FPS avg | 1% low | p99 ms | Kept |
|---|---|---|---|---|---|---|
| 0 | 3DW title | Eden defaults, Standard perf mode (1x res, FIFO, sync GPU) | 25.2 | 10.0 | 100 | baseline |
| 1 | 3DW title | High Performance mode | 35.3 | 15.0 | 66.7 | yes |
| 2 | 3DW title | resolution 0.75x | 44.1 | 20.0 | 50.0 | superseded |
| 3 | 3DW title | resolution 0.5x | 55.8 | 30.0 | 33.3 | yes |
| 4 | 3DW title | VSync Mailbox | 55.4 | 30.0 | 33.3 | no (noise; panel is 60 Hz) |
| 5 | 3DW title | async GPU emulation on (Android default is off) | 57.3 | 30.0 | 33.3 | yes |
| 6 | 3DW title | anisotropic filtering None | 57.75 | 30.0 | 33.3 | yes (within noise) |
| 7 | 1-1 gameplay | (same as 6) | **59.5** | **59.9** | 16.7 | ✅ target met |
| 8 | 1-1 gameplay | resolution 0.75x | 55.0 | 30.0 | 33.3 | no |
| 9 | 1-1 gameplay, **5-min soak** | config of #7 | **59.73** | **59.94** | 16.7 | ✅ no throttling, CPU 50–63 °C |

**SM3DW 60 fps config** (`configs/eden-config-sm3dw-60fps.ini`): High Performance mode, `resolution_setup=1` (0.5x),
`use_asynchronous_gpu_emulation=true`, `max_anisotropy=8` (None), everything else Eden default
(NCE CPU backend, GPU accuracy Low, GPU ASTC decode, FIFO vsync).

| 10 | World 1 map (free roam) | config of #7 | **59.96** | 59.93 | 16.7 | ✅ |

### Bowser's Fury (same cartridge, separate open-world mode)
| Scene | Resolution | FPS avg | 1% low | Notes |
|---|---|---|---|---|
| Opening area | 0.5x | – | – | **broken rendering**: 3D scene black (cyan with `rescale_hack=false`), HUD only |
| Opening area | 0.75x | 27.8 | 15.0 | renders correctly |
| Opening area | 1x | 26.6 | 20.0 | renders correctly |

Not resolution-bound (0.75x ≈ 1x) and no CPU thread saturated → bound by non-scaled GPU work or CPU↔GPU sync
on the stock Arm driver. 60 fps here would need a better GPU driver (PanVK) — settings alone won't get there.

Run #9 is `SECS=300 LOOPS=36 harness/run_sm3dw_play.sh <label>`; an earlier soak attempt was discarded because Mario hit Game Over and the tail measured a menu.

Bottleneck: GPU. No CPU thread saturated at 1x; fps scales with resolution.

## Mario Kart 8 Deluxe (v1.0.0 base, no update, no firmware): crash investigation
MK8D is an AArch32 title, so the NCE backend does not apply (Dynarmic A32 runs regardless of `cpu_backend`).

Symptom: ~24 s after boot (title screen, when the attract-mode race loads) the game calls nvmap `IocAlloc` with
`addr=0x068B0000`, an address not mapped in the guest. All ~870 other nvmap allocations are ≥ 0x40000000, so the
game's own heap/allocator state is corrupted before this. Eden asserts, GPU reads 208 unmapped pages, then a game
thread (TurboS.nss) jumps to address 0 and the title screen hangs (Mii select spins forever).

| Test | Result |
|---|---|
| Eden v0.2.1, defaults | crash @ ~24 s |
| CPU accuracy Accurate | crash @ ~25 s |
| CPU backend Dynarmic (explicit) | crash @ ~24.8 s |
| GPU accuracy High | crash @ ~24.6 s |
| Null renderer (no GPU emulation) | crash @ ~24.3 s → **not GPU / driver related** |
| CPU accuracy Paranoid (all JIT opts off) | crash @ ~55 s (slower, same failure) → **not a JIT optimization** |
| Eden v0.0.4 (Optimized build, separate package) | different crash @ 38 s (jump to 0x1fbd2c), app exits |
| Press L+R through the intro to skip attract mode | crash already happened during title load (~20 s) |
| NSP integrity (NCA SHA-256 vs. file names) | all 5 NCAs OK → **dump is intact** |

**Root cause (high confidence):** no firmware on the device. Eden then synthesizes the `MiiModel` system archive
(0100000000000802) as six 16-byte placeholder files with no texture/shape data
(`src/core/file_sys/system_archive/mii_model.cpp`). MK8D opens MiiModel ~12 s into boot (logged) and builds Mii
textures from it; the garbage leads to the bogus nvmap allocation. Also explains the blank "Select a Mii" grid.

**Needed from the owner:** a firmware dump from their Switch (and ideally the MK8D 3.0.x update, `0100152000022800`).

## Other findings
- Eden "Optimized" build (same commit 1f6734c, package spoofed as `com.miHoYo.Yuanshen` to hit vendor game whitelists):
  SM3DW 1-1 at 0.75x = 52.4 fps vs 55.0 on the normal build → no vendor boost on this device. Uninstalled.
- `com.mediatek.mt6893.gamedriver` (the `ro.gfx.driver.0` updatable driver) is an 8 KB stub APK with no driver libraries.
- PanVK: see the PanVK section below.

## PanVK (patched open Mali driver) vs. stock Arm driver
Stock PanVK (panvk-kbase-android 26.3.1) can't present in Eden on this device (vendor API 30). After four fixes
(`panvk/0001-android-anb-swapchain-on-vendor-api-30.patch`, details in `panvk/README.md`) it boots and renders
correctly. Eden v0.2.1, SM3DW 60 fps config (0.5x, async GPU, High Performance mode) + `driver_path`.

| Build | Scene | FPS avg | 1% low | Notes |
|---|---|---|---|---|
| anb-rel6 (QueueWaitIdle release) | SM3DW 1-1 | 49.9 | 30.0 | correct rendering; stock = 59.5 → **stock stays for SM3DW** |
| anb-rel6 | Bowser's Fury opening | 24.1 | 15.0 | **renders correctly at 0.5x** (black on stock) |
| anb-rel6 + `import.sync=0` | Bowser's Fury | 24.65 | 15.0 | per-submit dma-buf clean is not the limit |
| anb-fence7 (fence release wait) | Bowser's Fury | 29.0 | 15.0 | best BF result so far (stock 0.75x: 27.8) |
| anb-fence7, release mode 2 (no wait) | Bowser's Fury | 28.3 | 15.0 | release wait is not the limit |

| anb-fence7 + fast GPU time High | Bowser's Fury | 24.5 | 15.0 | no |
| anb-fence7 + DMA accuracy Unsafe | Bowser's Fury | 24.3 | 15.0 | no |
| anb-fence7 + VSync Mailbox | Bowser's Fury | 24.6 | 15.0 | no |
| anb-fence7 + **async presentation** | Bowser's Fury | **29.6 / 29.8** (2 runs) | **20.0** | yes: p90 33.3 ms, p99 50 ms (was 50 / 66) |

**Best Bowser's Fury config:** SM3DW 60 fps config + PanVK `anb-fence7` + `async_presentation=true` → a steady
~30 fps (p50 = p90 = 33.3 ms) with correct 0.5x rendering. Still short of 60.

Bowser's Fury is latency-bound, not throughput-bound, on both drivers: GPU load 44–64 %, Eden's busiest
threads (GPU, VulkanWorker, CPUCore_0) at 13–20 % of a core, frame times quantized at 33/50/66 ms.
Scene variance between BF runs (where Mario ends up, rain/Fury state) is a few fps.
