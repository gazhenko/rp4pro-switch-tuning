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

**SM3DW 60 fps config** (`configs/eden-config-sm3dw-60fps.ini`): High Performance mode, `resolution_setup=1` (0.5x),
`use_asynchronous_gpu_emulation=true`, `max_anisotropy=8` (None), everything else Eden default
(NCE CPU backend, GPU accuracy Low, GPU ASTC decode, FIFO vsync).

Bottleneck: GPU. No CPU thread saturated at 1x; fps scales with resolution.
