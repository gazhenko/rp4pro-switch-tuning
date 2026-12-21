# Results log

Device: RP4 Pro, Android 13, fw V1.0.0.164. Emulator: Eden v0.2.1, stock Arm Mali Vulkan driver (32.1.0) unless noted.
Metric: display-presented frames from SurfaceFlinger (`bench.py`), 35–40 s windows after shaders settle. Panel is 60 Hz.
Raw data (every frame time) in `results/`, screenshots of each run in `shots/`.

> **Current best (2026-12-07): tuned PanVK driver `rp4-g77-4t` (see "Driver-level work on PanVK"), handheld 1.0x (720p).**
> SM3DW 1-1 gameplay **59.87–59.96 fps** (p99 16.7 ms). SM3DW World 1 map **59.89–59.92 fps**.
> Bowser's Fury **57.0–57.5 fps** (30 s windows). Stock Arm driver, same harness: 55.8 / 48.9 / 33.3 fps.
> (`rp4-g77-3q`'s BF 59.8 relied on a missing GPU wait that could hang; fixed in `4o`, see "GPU hang investigation".)
> MK8D is on hold (needs a prod.keys dump with `master_key_11`).
> Status of every title on the device: `STATUS.md`.

## Device settings
| Setting | Stock | Tuned | How |
|---|---|---|---|
| Performance mode (quick settings) | Standard | **High Performance** | `settings put system performance_mode 2` (tile also sets `fan_mode=5`) |
| Fan | Off (`fan_mode=0`) | Sport via High Performance (`fan_mode=5`) | |

High Performance also pins the GPU DVFS floor (`/sys/kernel/ged/hal/custom_boost_gpu_freq` 24 → 0, top OPP).

## Super Mario 3D World + Bowser's Fury (update 1.1.0 applied)
> Correction (2026-12-05 late): Eden auto-applies the 1.1.0 update NSP sitting next to the base game in the
> games folder (log: `RomFS: Update (v0.1.0) applied`), so **every run in this log is the updated game**
> (executable build ID `891687F016A18F17`), not v1.0 as originally labelled.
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

### Docked mode: the real unlock for Bowser's Fury
Bowser's Fury is **capped at 30 fps in handheld mode by the game itself** (60 fps only docked — Digital Foundry /
Nintendo Life 2021 analysis). Eden defaults to handheld (`[System] use_docked_mode=0`), which is why every
handheld run above locks at 33.3 ms. 3D World runs 60 in both modes. Switching Eden to docked
(`use_docked_mode=1`) uncaps BF; docked renders at 1080p base, so the scale factor has to drop.

| Driver | Mode / res | Scene | FPS avg | 1% low | GPU load | Notes |
|---|---|---|---|---|---|---|
| PanVK fence7 | docked 0.5x | BF opening | 34.3 / 34.1 | 30 | 74 % | uncapped, GPU-heavy |
| PanVK fence7 | docked 0.25x | BF opening | 42.6 | 30 | 68 % | Mailbox 42.3, Immediate 42.3, CPU ASTC 42.8 |
| stock | docked 0.25x | BF opening (load slot) | 49.3 | 30 | 59 % | same scene as PanVK |
| stock | docked 0.25x | BF opening, fast GPU time Normal | 49.7 | 30 | 59 % | no change |
| stock | docked 0.25x | BF new-game opening (walking) | 50–54 | 30 | 43–51 % | 3 runs, different scene |
| stock | docked 0.5x | **SM3DW 1-1** | 53.1 | 20 | 53 % | docked 0.5x too heavy for 3D World |
| stock | docked 0.25x | **SM3DW 1-1** | **59.8** | **59.9** | 39 % | ✅ 3D World still 60 |

| stock | docked 0.25x, baseline (rerun) | BF opening | 49.7 | 30 | 59 % | |
| stock | docked 0.25x, `skip_cpu_inner_invalidation` | BF opening | 49.4 | 30 | 59 % | no |
| stock | docked 0.25x, `gpu_unswizzle_enabled` | BF opening | 48.9 | 30 | 60 % | no |
| stock | docked 0.25x, **`barrier_feedback_loops=false`** | BF opening | **58.9 / 58.9** (46 s + 91 s) | 30 | 61 % | ✅ +9 fps, rendering unchanged |
| stock | docked 0.25x, `barrier_feedback_loops=false` | **SM3DW 1-1** | **59.7** | 59.9 | 38 % | ✅ |

| stock | **combined config, 5-min soak, Mario moving** | **Bowser's Fury** | **59.29** | 30 | 53 % | ✅ per-30 s: 57.1 59.8 59.9 59.9 59.9 60.0 59.9 58.6 59.2 58.6; CPU ≤ 68 °C |
| stock | **combined config, 5-min soak** | **SM3DW 1-1** | **59.96** | 59.9 | – | ✅ per-30 s: 59.8–60.0; CPU ≤ 64 °C |

`barrier_feedback_loops` (Eden "Barrier feedback loops", default on) inserts a pipeline barrier whenever a render
target is also sampled in the same pass. Bowser's Fury's fur/grass shaders hit that path constantly; on the Arm
driver each barrier is a full flush. Off → no visible artifacts in the opening area.

**Combined config (one Eden config covers both modes — same title ID):** docked, 0.25x, stock driver, async
presentation, barrier feedback loops off → **SM3DW 59.7 fps, Bowser's Fury 58.9 fps** (vs. a hard 30 handheld). Handheld 0.5x remains the
sharper option for 3D World alone. BF in docked mode is limited by a serial CPU↔GPU chain (no thread saturated,
GPU 59 %, big cores held at 1.74 GHz by the governor; CPU frequency controls need root).

Harness safety: the BF Resume/New Game menu wraps — pressing up from Resume selects New Game, which offers to
erase a save. `run_bf_bench.sh` never presses up/down there; `select_mode.sh` detects the selector by colour.
Save backed up before further testing (outside the repo). The BF save slots 2–4 are test new-games from this session.

### ~720p constraint (owner requirement 2026-12-05: resolution 1.0x, or at least ≈720p)
Handheld 1.0x = 720p; docked 0.75x = 810p (docked 0.5x = 540p and handheld 0.75x = 540p don't qualify).
All runs: stock driver unless noted, barrier feedback loops off, async presentation on, High Performance mode.

| Config | Title / scene | FPS avg | 1% low | GPU load | Notes |
|---|---|---|---|---|---|
| handheld 1.0x | SM3DW 1-1 | 45.0 | 20 | 61 % | best ≈720p result for 3D World |
| handheld 1.0x, fast GPU time Normal | SM3DW 1-1 | 46.3 | 20 | 62 % | within noise |
| handheld 1.0x, PanVK fence7 | SM3DW 1-1 | 42.0 | 30 | 65 % | slower |
| docked 0.75x | SM3DW 1-1 | 41.5 | 30 | 63 % | |
| docked 0.75x | Bowser's Fury | 29.3 | 20 | 75 % | BF needs docked (handheld caps at 30) |
| docked 0.75x, fast GPU time Normal | Bowser's Fury | 29.3 | 20 | 77 % | no change |
| docked 0.75x, PanVK fence7 | Bowser's Fury | 27.2 | 20 | 82 % | slower |

At ≈720p neither mode reaches 60 with emulator settings: SM3DW tops out ~45, Bowser's Fury ~29. All
emulator-side levers already found (High Performance mode, async GPU, barrier feedback loops off, async
presentation, anisotropy off, GPU accuracy Low) are applied; vsync mode, DMA accuracy, fast GPU time, ASTC mode,
GPU unswizzle, CPU invalidation skip and the PanVK driver don't help. Remaining headroom would have to come from
game-side graphics mods (bloom / DRS / FXAA / shadow patches), which exist for this title but aren't public.

### Game data patches (owner-approved: own patches instead of lowering resolution)
Approach: decrypt the owner's NSP/update with their keys (hactool, inside the build container), read the
stage archives (Yaz0 + SARC), and edit the agl render-parameter files (AAMP, names resolved by CRC32 against
strings in the game executable). Patched stages install as an Eden LayeredFS mod
(`load/010028600EBDA000/<mod>/romfs/StageData/<Stage>.szs`). Tools: `harness/re/{sarc,aamp,patchszs}.py`,
`harness/stage_mod.sh`. No game data is stored in this repo.

Bowser's Fury's opening area is driven by `SingleModeOceanPhase0Stage` (verified: zeroing its directional light
darkens the scene; the same edit in `SingleModeOceanStage` changes nothing). SM3DW 1-1 is `EnterCatMarioStage`.

| Patch (all areas of the stage) | Title / config | FPS avg | 1% low | GPU load |
|---|---|---|---|---|
| none (baseline) | BF, docked 0.75x | 29.3 | 20 | 75 % |
| shadows off (casters off, map 256) | BF, docked 0.75x | 30.9 | 20 | |
| bloom off | BF, docked 0.75x | 32.6 | 20 | |
| light streak off | BF, docked 0.75x | 29.1 | 20 | |
| DOF + AA off | BF, docked 0.75x | 29.5 | 20 | |
| **all of the above** | BF, docked 0.75x | **35.6** | 20 | |
| none (baseline) | SM3DW 1-1, handheld 1.0x | 45.0 | 20 | 61 % |
| **bloom + shadows + DOF off** | SM3DW 1-1, handheld 1.0x | **53.0** | 20 | 65 % |
| + cube-map illuminants off | SM3DW 1-1, handheld 1.0x | 52.1 | 20 | |

Post-processing accounts for ~15–20 % of the frame. The remainder scales with pixel count (0.25x → 0.75x
docked roughly doubles frame time) but the GPU never reads above ~65–75 % busy, so the frame is a mix of
pixel work (G-buffer, shell-fur grass/trees, water) and Eden CPU↔GPU serialization.

### Code patch: Bowser's Fury handheld 30 fps cap removed (`patches/bf-handheld-60fps.pchtxt`)
Eden IPSwitch patch for main build ID `891687F0…ECC1` (v1.1.0), installed as
`load/010028600EBDA000/<mod>/exefs/`. Found by static RE plus Eden's GDB stub (halting the guest to read the
frame-pointer chain; breakpoints crash Eden, so only halt + read):

* MainThread sits in `nn::os::WaitSystemEvent(vsync)` at main+0x96bdfc, inside the game's frame loop. The wait
  is gated by a framework flag (`[fw+0x27b]`), set in BF handheld. Every frame that misses 16.7 ms then waits
  for the next vsync, so BF quantizes to exactly 30.0 fps (p50/p90 33.3 ms). Docked runs skip the wait and are
  not quantized (29.3 / 35.6 fps above).
* Patching only the NVN present interval (setter 0x7198b8, window builder 0x719d28) and sead's interval-based
  vsync loops (0x712af0/0x712d3c/0x712dac/0x712c44) changed nothing on its own (still 30.0). The cap is the
  per-frame vsync wait: 0x96bde4 `cbz w8` → `b` removes it.

| Config (BF opening area, handheld 1.0x = 720p, all-off stage mod) | FPS avg | p50 ms | GPU load |
|---|---|---|---|
| no code patch | 30.0 | 33.3 | 64 % |
| present interval + sead loops forced to 1 | 30.0 | 33.3 | 64 % |
| + game vsync-wait skipped (full patch) | **34.3** | 33.3 | 82 % |

With the cap gone, BF at 720p is GPU-bound at ~34 fps. That is the same level as docked 0.75x (810p) with the
same mod, 35.6.

### Best ≈720p state (handheld 1.0x, stage mods + BF cap patch, `configs/eden-config-720p-best.ini`)
Further Eden knobs on SM3DW 1-1 (handheld 1x, all-off mod), each vs 52.8 fps: anisotropy Default 51.96,
Mailbox vsync 47.28, optimized vertex buffers + skip CPU inner invalidation 52.79, **fast_gpu_time 0 → 53.86**.
Eden is not CPU-bound here (top -H: busiest threads ~20 % of a core, 612 % of 800 % idle). The GPU reads ~64 %
busy in SM3DW and 82 % in BF. Big cores sit at ~1.74 GHz, and without root CPU/GPU clocks can't be pinned.

Code patch `patches/ssao-off.pchtxt` (agl SSAO draw at 0x79e380 and the game's whole SSAO pass at 0x95a364,
both gated on `is_enable` at +0x840): SM3DW 54.34 / 53.69 fps vs 53.86. That is within run-to-run noise
(±0.7), so SSAO costs nothing measurable (no stage sets it). Not installed.

Driver check at the same state (SM3DW 1-1, handheld 1x, all-off mod, fast_gpu_time 0): **PanVK 50.24 fps at
69 % GPU load vs stock Arm r32p1 (Vulkan driver 32.1.0) 53.86 fps at 64 %**. PanVK spends more GPU time per
frame (its shader compiler is younger), so it is not the route to 60. The stock driver is closed and can't be
tuned without root; the remaining driver lever is a newer Arm Mali userspace driver loaded via Eden's
custom-driver path, if it works with the device's r32 kernel module.

CPU/GPU overlap test (`patches/gpu-wait-off.pchtxt`, not installed): the frame loop ends with
`nvnSyncWait(gpuDone, -1)` (main+0x96c0b8 / 0x712e20, plus the window-sync variants 0x96c070 / 0x712d20), which
serializes CPU and GPU. That matches SM3DW's ~64 % GPU load with idle CPU threads. Turning these waits into
`nop` crashes Eden during boot in `Tegra::Engines::Maxwell3D::ProcessMethodCall`: the guest reuses command memory
before Eden's GPU thread has consumed it. The wait is load-bearing, so this route is closed.

| Title | Resolution | FPS avg | Patches |
|---|---|---|---|
| SM3DW 1-1 | handheld 1.0x (720p) | **53.9** | stage mod (bloom/shadow/DOF off), fast_gpu_time 0 |
| Bowser's Fury | handheld 1.0x (720p) | **34.1** | Phase0 all-off mod + exefs cap patch, GPU-bound |

With the stock driver, 60 fps at ≈720p is not reached. The only 60 fps configuration for both titles is docked
0.25x (see "Docked mode"). It falls outside the owner's resolution constraint and is kept for reference.
**Superseded by the tuned PanVK driver below** (SM3DW 1-1 at 60.0 fps, BF at 47.4 fps, both handheld 1.0x).

### Driver-level work on PanVK (open Mali Vulkan driver), started 2026-12-06
Baseline at the best 720p state (SM3DW 1-1, handheld 1x, all-off mod, fast_gpu_time 0): stock Arm r32p1
**53.9 fps** vs PanVK **50.2–50.8 fps**. The GPU runs at its maximum 836 MHz throughout
(`/sys/class/misc/mali0/device/clock`), with kbase utilization 64–86 %: the frame is GPU-limited with some
idle gaps. The G77 (Valhall v9, JM) backend is not upstream Mesa; it is the panvk-kbase-android patch stack
(`patches/jm-v9`).

| PanVK change (SM3DW, same scene) | FPS avg | Note |
|---|---|---|
| baseline build | 50.24 / 50.75 | |
| `PANVK_DEBUG=no_crc` (no transaction-elimination CRC) | 50.42 | noise |
| `PANVK_DEBUG=hsr_prepass` | 50.07 | noise |
| AFBC on Eden's STORAGE-flagged colour targets (`panvk/0002-…patch`, `debug.mesa.panvk.afbc.storage=1`) | 50.95 | AFBC confirmed active on the 1920×1080 targets via log; renders correctly; no gain |

**Hardware-counter profile** (`tools/malicnt`: a 9 KB native reader for kbase's hwcnt interface. `/dev/mali0`
is world-accessible, so it needs no root and sees every driver. Build with NDK clang; capture via
`harness/profile_sm3dw.sh`, decode with `tools/malicnt/decode.py`). SM3DW 1-1, same settings, per frame, at 836 MHz:

| per frame | stock r32p1 (53.8 fps) | PanVK (50.1 fps) |
|---|---|---|
| GPU_ACTIVE | 11.98 M cyc (14.3 ms, 77 % of frame) | 12.48 M cyc (14.9 ms, 75 %) |
| fragment slot JS0_ACTIVE | 10.20 M | 8.79 M (less fragment work) |
| vertex/compute slot JS1_ACTIVE | 1.85 M | 3.81 M (2.1×) |
| TILER_ACTIVE | 0.96 M | 1.98 M (2.1×) |
| JS1_WAIT_DEPEND | 0.35 M | 3.00 M (8.5×) |
| ATTR_INSTR | 2.1 M | 10.5 M (5×) |
| LS_MEM_READ_SHORT | 2.6 M | 10.7 M (4×) |
| triangles / visible | 107 k / 36 k | 104 k / 34 k (same work) |

Findings:
1. On both drivers the GPU is idle ~23 % of every frame (~4.3 ms). The game waits for the GPU at the end of
   each frame (`nvnSyncWait`, see above), so guest CPU time and Eden's command translation sit on the critical
   path. The GPU work alone (14.3 ms on stock) would fit in a 60 fps frame.
2. Eden's critical threads run mostly on the A55 little cores (`ps -T` PSR sampling: CPUCore_0 ~70 %, GPU
   thread ~75 % on cpu0–3). A driver-side pinning thread (`PANVK_BIGCORE=F0`, runs inside Eden's process, so
   no root) moves them to the A78s: PanVK 50.2 → 51.6 fps.
3. PanVK loses to stock on the vertex/geometry side, not on fragments. Shader disassembly
   (`BIFROST_MESA_DEBUG=shaders` + `PANVK_STDERR`): vertex attributes are already vector loads
   (`LD_ATTR_IMM.v4/v3`). Constant-buffer reads are `LD_PKA` memory loads (4 077 × i128, 2 815 × i32,
   2 060 × i64 …). PanVK pushes only API push constants and sysvals into FAU. It does not push UBO ranges the
   way the Gallium driver (`bi_opt_push_ubo`) and Arm's driver do, and Eden keeps all guest constant buffers
   in UBOs.

Projection: PanVK's fragment cost is already below stock. With a stock-level vertex path (UBO pushing,
fewer dependency stalls), PanVK's GPU time per frame would be ~12.7 ms. With big-core pinning that gives
roughly 16.7–17 ms per frame, i.e. ~58–60 fps in SM3DW 1-1 at 720p. Bowser's Fury (34 fps) stays out of
reach.

#### UBO pushing for the G77 (in `panvk/0003-rp4-g77-perf-cumulative.patch`, `debug.mesa.panvk.ubo.push`)
Turnip-style constant pushing, built on the compiler's existing `bi_opt_push_ubo` pass, which PanVK never enabled:
- **Compiler:** new `pan_compile_inputs.fau.pushable_ubo_table`. Only set-0 UBOs (resource table 1) are
  promoted, the Gallium-only blend-constant slot is skipped, and the analysis covers the first 32
  descriptors of the set. Enabled only for the hardware VS variant and the main FS. The GPU-prerast and
  tessellation compute variants are left alone.
- **Draw time:** for each promoted FAU word, read set 0's buffer descriptor to get the address. The
  driver keeps a registry of app-mapped memory, which turns the GPU address into the CPU mapping, and the
  32-bit word is copied into the push-uniform block. Shaders with promoted words get fresh push uniforms on
  every draw. Reads past the descriptor's size return 0, as robust access would.
- **Fallback:** if a buffer isn't CPU-mapped (device-local), a 32-thread libpan kernel
  (`panlib_rp4_ubo_gather`) copies the words on the GPU. The draw's vertex job waits on it with a job
  barrier. SM3DW never needs it: Eden copies each ≤4 KB cbuf into a host-visible ring at bind time.
- **Bug found along the way:** PanVK pads `info.fau.count` to an even word count. The pad word is neither
  a constant nor a relocation, so `pan_fau_foreach_reloc` saw it as "UBO 0, offset 0". It is now marked as
  a zero constant.

Correctness log over a 37 s run: 94.8 M words pushed from the CPU, 0 unresolved, 0 copied on the GPU. Screenshots match.

| SM3DW 1-1, 720p handheld, `PANVK_BIGCORE=F0` | FPS avg | p50 / p99 ms |
|---|---|---|
| PanVK without UBO push | 51.6 | |
| PanVK + UBO push (ubopush1/3/4 builds) | **56.07 / 56.00 / 55.94** | 16.66 / 33.3 |
| stock Arm r32p1 (reference) | 53.9 | |

| per frame (836 MHz) | PanVK before | PanVK + UBO push | stock |
|---|---|---|---|
| GPU_ACTIVE | 12.51 M | **11.17 M (13.4 ms)** | 11.97 M |
| JS1 (vertex) active | 3.79 M | 3.11 M | 1.85 M |
| JS1_WAIT_DEPEND | 2.93 M | 2.36 M | 0.35 M |
| TILER_ACTIVE | 1.96 M | 1.58 M | 0.96 M |
| ATTR_INSTR | 10.6 M | **1.67 M** | 2.11 M |
| LS_MEM_READ_SHORT | 10.8 M | **1.87 M** | 2.60 M |

PanVK now needs less GPU time per frame than Arm's driver. The median frame is already vsync-locked at
16.67 ms, and the average is pulled down by occasional 33 ms frames. The vertex chain still spends 2.4 M
cycles per frame on dependency waits (stock: 0.35 M). That is the next driver target.

#### Unchained tiler jobs (`debug.mesa.pan.no.tiler.chain`)
The JM job-chain helper (`pan_jc_add_job`) makes every tiling job depend on the previous one
(`global_dep = tiler_dep`). That serialises the vertex shading of consecutive draws: each IDVS job waits for
the previous one to finish. Arm's driver stalls 7× less (`JS1_WAIT_DEPEND` 0.35 M vs 2.4 M cycles per frame)
with the same number of vertex jobs per frame (369 vs 372). With the dependency dropped on v6+:

| per frame | chained | unchained |
|---|---|---|
| GPU_ACTIVE | 11.17 M | **9.94 M** |
| JS1 (vertex) active | 3.11 M | 1.71 M |
| JS1_WAIT_DEPEND | 2.36 M | 0.014 M |
| TILER_ACTIVE | 1.58 M | 1.00 M |

No GPU faults. Primitive order is preserved: transparency, decals, HUD and blob shadows render correctly
across a 6-shot gameplay burst. The tiler consumes jobs in chain order. SM3DW (old harness, see below):
56.0 → 58.6 fps.

#### AFBC on Eden's storage-flagged colour targets (`debug.mesa.panvk.afbc.storage`, from `0002`)
No gain at 50 fps; worth +0.3–0.5 fps here because frames sit right at the vsync edge. Tile writeback
(`BEATS_WR_TIB`) drops 38 % and GPU time per frame falls to 8.98 M cycles (10.7 ms). Renders correctly.

#### Tried, no gain (kept as opt-in knobs or dropped)
- **ADPF performance-hint session** (`PANVK_ADPF`): Android's `performance_hint` service reports
  `HAL Support: false`, so `createSession` fails. Not usable on this firmware.
- **SCHED_IDLE spinner on the A78 cluster** (`PANVK_CPU_SPIN`): holds the cluster at 2.6 GHz, but fps is
  unchanged and CPU temperature rises to 79.5 °C. CPU clock is not the limiter.
- **No ORDER dependency between fragment atoms** (`PANVK_FRAG_NODEP`): no change in `JS0_WAIT_FINISH` or fps.
- **Lock-free last-hit cache for the UBO-push memory registry**: no measurable change; kept because it is cheaper.

#### Benchmark harness correction (2026-12-06)
`run_sm3dw_play.sh` pressed A on the World 1 map, but Mario is parked just *below* the 1-1 node, so the press
did nothing. The bench's own first stick-up + jump entered the level. Every SM3DW number before this point
(stock 53.9, PanVK 50.2 → 58.6 …) therefore covered ~6 s of world map + ~4 s of the "WORLD 1-1" title card +
~25 s of 1-1 gameplay. That is still a fair comparison between drivers, since every run had the same offset,
but it is not a gameplay-only number. Found by aligning `bench.py` frame timestamps (new `t0_ns` field)
with 100 ms hardware-counter samples and a screenshot burst. The harness now walks onto the node, presses A
until the title card shows, and waits 20 s (`ENTER=old` reproduces the old behaviour). `MAP_BENCH=1`
benches the map on its own.

#### Final results: `Mesa-PanVK-26.3.1-rp4-g77-1` (all tuned settings on by default)
Handheld 1.0x (720p), stage mods + BF cap patch as in "Best ≈720p state". No `setprop` needed; each tuned
setting can be turned off with `adb shell setprop debug.mesa.<knob> 0` (`panvk.ubo.push`,
`pan.no.tiler.chain`, `panvk.afbc.storage`, `panvk.bigcore`).

| Scene (corrected harness) | stock Arm r32p1 | PanVK rp4-g77-1 | |
|---|---|---|---|
| **SM3DW 1-1 gameplay** | 55.84 | **60.02 / 60.02 / 60.02 / 59.99** | p99 16.68 ms, max 16.7 ms: every frame on vsync |
| SM3DW World 1 map (idle) | 48.94 | 54.29 / 53.68 | |
| **Bowser's Fury** opening area | 33.29 | **47.42 / 47.31** | same save slot; spawn screenshots identical on both drivers |

Contribution of each change (old harness, i.e. map + title card + gameplay, SM3DW):

| PanVK build / setting | FPS avg |
|---|---|
| fence7 (upstream panvk-kbase-android + ANB fix) | 50.2–50.8 |
| + big-core pinning (F0) | 51.6 |
| + set-0 UBO push | 56.0 (3 builds: 56.07 / 56.00 / 55.94) |
| + unchained tiler jobs | 58.6 (58.57 / 58.73 / 55.71 with one 600 ms hitch) |
| + AFBC on storage targets | 58.8–59.1 |

What still limits the map and BF: the GPU is never saturated (map 11.6 ms of GPU per frame). Work arrives
in many small kbase atoms (66 render passes and 489 vertex jobs per frame on the map), and the game waits
for the GPU at the end of every frame (`nvnSyncWait`). So per-pass submission/dependency latency and the
CPU half of the frame add up to more than 16.7 ms. Next driver target: batch more render passes per atom pair.

Conclusion so far: framebuffer bandwidth is not the limiter. The remaining candidates are shader code
quality (Valhall compiler vs Arm's), and idle gaps from CPU↔GPU synchronisation. Both need GPU hardware-counter
profiling: `/dev/mali0` is world-accessible, so a small native counter reader can profile the stock and PanVK
drivers alike.

Tooling notes: Mesa options come from Android properties `debug.mesa.<name>` (e.g. `debug.mesa.panvk.debug`).
Eden re-extracts a custom driver only when `meta.json` `name` changes, so bump it on every rebuild.

#### JM job scheduling for the G77: `rp4-g77-2*` / `rp4-g77-3*` (2026-12-06)
Bowser's Fury is fragment-bound (shell-fur overdraw), but the GPU still went idle between jobs. Hardware
counters showed `JS0_ACTIVE + JS1_ACTIVE ≈ GPU_ACTIVE`: fragment jobs (slot 0) and vertex/compute jobs
(slot 1) never overlapped, on PanVK and on the stock driver alike. kbase runs a context's atoms on each slot
in order. An atom whose dependency is a pending atom on another slot is queued with that dependency
unresolved and holds up every later atom on its slot. PanVK ordered every vertex/compute-only batch after
all earlier fragment work. Eden sends ~95 such batches per frame (uploads, query resets, compute passes)
between ~33 render passes, so slot 1 spent most of each frame stalled behind slot 0.

| Build | Change | BF fps |
|---|---|---|
| `g77-2a` | baseline for this round (= `rp4-g77-1` + diagnostics) | 46.7–47.8 |
| `g77-2b` | early-ZS from the shader's `earlyzs_lut` (`panvk.earlyzs.lut`) | 48.3 |
| `g77-2h` | upper bound: vertex/compute batches ignore barriers (unsafe, measurement only) | 58.26 |
| `g77-3a` | barrier-aware ordering (`panvk.rp4.sched`): such a batch waits for fragment work only after a barrier from fragment-side stages; occlusion-query availability written by the counting batch's own fragment chain; a query reset waits only for the fragment atom that last made that query available | 51.76 |
| `g77-3e` | + event waits follow the `vkCmdSetEvent2` atom only; separate scratch (TLS) buffer for batches without a framebuffer | 50.97 |
| `g77-3f` | **compute chain on job slot 2** (`panvk.rp4.js2`): batches without a framebuffer run as their own chain on JS2 (the G77's JS2 takes NULL/WRITE_VALUE/CACHE_FLUSH/COMPUTE jobs, `BASE_JD_REQ_JOB_SLOT`); render passes wait for it only after a barrier from compute/transfer stages | 53.69 |
| `g77-3g` | + query resets in a batch of their own on the vertex chain. A wait on a pending fragment atom goes behind a dependency-only atom, so it doesn't hold up slot 1. | **57.12** |
| `g77-3i` | + 3 or 4 tiler heaps instead of 2 (`panvk.rp4.heaps`): a render pass's vertex/tiler job waits for the fragment job 3–4 passes back instead of 2. Free paths refuse batches that own a tiler context. Query-reset batches get their own scratch buffer. | 3 heaps: 57.74 / 59.02 / 58.57; 4 heaps: 58.23 / 59.20 / 59.39 |
| `g77-3j` | 4 heaps by default; diagnostics off | **58.13 / 58.68 / 58.94** (30 s) |
| `g77-3n` | submit path: one pass to allocate a kbase atom number (the old loop scanned the 256-entry table once per candidate number); JS2 atoms take the compute chain and the vertex chain in their two dependency slots instead of a join atom | (profiling build) |
| `g77-3o` | + no join when the newest fragment atom already follows the newest vertex atom | 59.52 (1 run) |
| `g77-3q` | + **semaphore waits joined on the GPU**: with more than one wait semaphore, PanVK passed the first to the GPU and **blocked the CPU inside `vkQueueSubmit()`** on the others. Eden submits with two waits, so its submit thread stalled on the GPU every frame. | **59.86 / 59.76 / 59.70** (30 s) |

`g77-3q` on the other scenes: World 1 map **59.93** (p99 16.7 ms), 1-1 **60.02** (p99 16.68 ms). No hangs or failed atoms.

How the submit-path problem was found: `debug.mesa.panvk.rp4.prof 1` logs the CPU ms per second spent in draw
recording, render-pass begin/end, barriers, queue submit and its parts. Eden's `VulkanWorker` thread is
the one that records and submits.

| BF, ms of CPU per second | draws | queue submit | per-batch submission | semaphore waits | resubmitted batch reset |
|---|---|---|---|---|---|
| `g77-3k` | 267 | 789–877 | 446 | — | — |
| `g77-3p` | 278 | 605–683 | 135–154 | **324–426** | 156–180 |
| `g77-3q` | 278–289 | **271–296** | 147–158 | 2.5–3.9 | 170–181 |

The GPU was only 85% busy and no CPU thread was saturated (`VulkanWorker` 53%). Frames missed vsync in bursts every
~10 frames. Fragment work was not the limit: the submit thread was waiting on the GPU, and the GPU then waited
for the next submit.

`g77-3j` on the other scenes: SM3DW World 1 map **59.95** (p99 16.69 ms), 1-1 gameplay **59.97** (p99 16.68 ms).
Hardware counters for BF on `g77-3g`: GPU active 85% of wall time in every 100 ms window (p10 0.82, p90 0.87).
Fragment slot 71%, vertex slot 23%, compute slot (JS2) 6%. `results/counters/bf-live-g77-3g.bin`.

GPU hang seen during the BF load screen. Build `g77-3h` (`g77-3g` + heap count + scratch slots, before the
tiler-context guard) hung on 2 of 4 runs: fences unsignalled for ~3 s, then kbase reports TERMINATED
fragment atoms and the game continues. Not seen on `g77-3g` (0/3 checked), `g77-3e` (0/1) or `g77-3i`/`g77-3j` (0/9).
The cause is not identified. Benchmark windows start after loading, so fps numbers are not affected. Every
run now checks logcat for `didn't signal` / failed atoms.

`g77-3g` on the other scenes: SM3DW World 1 map **59.93** (was 54.3), 1-1 gameplay 60.02 (unchanged, every
frame on vsync). Screenshots of all three show the same rendering as before (`shots/*-g77-3g*.png`). No GPU
faults in logcat. Per 4096 batches in BF, `g77-3g` sends ~2750 vertex/compute batches with no fragment wait,
~1280 compute batches on JS2 that wait for fragment work, and ~33 render passes that wait for the compute chain.

New knobs (Android properties `debug.mesa.<name>`, `1`/`0`):
`panvk.rp4.heaps` (2–4, default 4), `panvk.rp4.sched` (default on), `panvk.rp4.js2` (default on, needs `rp4.sched`), `panvk.earlyzs.lut` (default
on). Diagnostics, default off: `panvk.batch.stats` (batch kinds, barrier histogram, scheduling reasons to
logcat), `panvk.image.log` (render-target formats), `panvk.vtc.nodep` (unsafe, measurement only).

#### GPU hang investigation (2026-12-06/07, builds `g77-3r` … `g77-4d`)
The library survey found a hang in FINAL FANTASY IV: during the opening (airship to Baron transition) the GPU
stops for ~4 s, then kbase reports `JS: Job Hard-Stopped (took more than 50 ticks at 100 ms/tick)` on slot 1,
every queued atom fails with event 0x4 (TERMINATED), and Eden aborts with `VK_ERROR_DEVICE_LOST`. Repro:
New Game, then press A every 1.5 s (≈4 min per run). Hang screenshots: `shots/ff4r-*-hang.png`.

A job-chain dump added to the driver (`kbase: rp4 chain …`, on the first failed atoms; GPU addresses are
translated through a registry of live BOs) showed the stuck job: a single MALLOC_VERTEX (IDVS) job with no
scoreboard dependencies, still running when it was killed. A vertex job that runs for seconds suggests a
shader loop driven by bad input data.

| Experiment | FF IV runs that hung | BF | Conclusion |
|---|---|---|---|
| `3q` defaults | 2 of 2 (+3 of 3 on 3s/3u) | 0/3 earlier | reproduces |
| tiler jobs chained again (`pan.no.tiler.chain=0`) | 0/1 | 1 of 3 hung, 57.1 fps | not the cause |
| every rp4 knob off | 0/1 | | one of the changes |
| 2 tiler heaps instead of 4 | 2 of 2 | | not the heap count |
| **UBO push off** (`ubo.push=0`) | **0 of 11** | 0/4, **56.1 fps** | push involved |
| push words copied on the GPU at execution time (`3v`) | 0/2 | 0/2, 52.9 fps | correct values, too slow |
| GPU copy only for pages with pending transfer writes (`3w`) | 1/2 | 1/2 | no page ever pending |
| words re-read at `vkQueueSubmit()` (`3x`) | 0/3 | 0/3, 42.5 fps | no word changed between record and submit |
| + pages bound as storage buffers (`3y`) | 0/3 | 0/3, 59.6 | no overlap found |
| + writes by earlier command buffers in the same submit (`3z`) | 0/3 | 2/3 | none found |
| + CPU cache invalidate before reading (`4a`/`4b`) | 1/8 | 0/5, 59.8 | sources are not CPU-cached |
| push for fragment shaders only (`4d`) | 1 confirmed of 4 | 1 of 3 (982 failed atoms), **59.8** | not fixed |

Note: the harness used to count `didn't signal` (a fence wait over 1 s) as a hang. Only runs with
`JM atom … failed` lines are confirmed GPU hangs; the scripts now use that rule.

**Root cause (found 2026-12-07).** The pushed values were never wrong; push only changed the timing. Bisecting with
full push (`ubo.push=1`, which hung most FF IV runs):

| Setting on `4d`, full push | FF IV runs OK | kbase hard-stops |
|---|---|---|
| scheduler off (`rp4.sched=0`) | 4 of 4 | 0 |
| compute job slot off (`rp4.js2=0`) | 4 of 4 | 0 |

So the bug is in the job-slot-2 compute chain. A pipeline barrier from compute/transfer to later work set a "wait for
the compute chain" flag on the **next batch only**. When that next batch was itself compute, it went to slot 2,
used up the flag, and the draws after it ran without waiting for the earlier compute work. The same happened to the
per-command-buffer wait when a command buffer started with a compute batch. The vertex job then read a buffer that
a copy was still writing: `DATA_INVALID_FAULT` in a MALLOC_VERTEX job, or a vertex job that never ends.

Eden records this pattern constantly: in 20 s of BF it issued ~41,000 `ALL_COMMANDS → TRANSFER` barriers (before a
copy) and ~57,000 `TRANSFER → ALL_COMMANDS` barriers (after a copy), so almost every copy is followed by draws that
must wait for it.

Fix builds (BF = Bowser's Fury, 30 s, default push = fragment-only):

| Build | Change | BF fps | failed atoms |
|---|---|---|---|
| `4e` | carry the compute wait past compute-only batches | 55.7 / 55.7 / 56.0 | 0 |
| `4f` | drop the blanket wait at each command buffer start; track a barrier at the end of a command buffer instead | 56.1 / 56.0 / 55.9 | 0 |
| `4g` | wait only for the compute atom from before the barrier, not newer ones | 56.4 / 56.5 / 56.9 | 0 |
| `4h` | compute that feeds the next draw runs on the vertex slot (now off: no gain) | 56.8 / 56.8 / 56.6 | 0 |
| `4j` + `rp4.js2=0` | for comparison: no compute slot at all | 51.2 / 51.3 / 51.2 | 0 |
| `4k` | carry the wait only when the barrier's second scope has graphics stages | 56.7 / 56.9 / 56.9 | 0 |
| `4n` | `vkCmdSetEvent` keeps the chain atoms; a wait adds only dependencies the batch lacks (joins 5,400/s → 2,700/s, job ioctls 16,100/s → 13,300/s) | 56.9 | 0 |
| **`4o`** | as `4n`; barrier log switch cached | **57.4 / 57.3 / 57.0** | **0** |

`4o` full check: SM3DW World 1 map **59.92** (p99 16.71 ms), 1-1 **59.96** (p99 16.70 ms), FF IV 3 of 3 OK with
default push and 4 of 4 OK with full push, no kbase hard-stops in dmesg. The ~2.6 fps BF gap to `4d` is the GPU
actually waiting for copies before the draws that read them, which `4d` skipped.
New debug switches: `debug.mesa.panvk.rp4.barlog=1` (histogram of compute barriers), `debug.mesa.panvk.rp4.prof=1`
now also logs atoms per source line (`rp4 sites/s`).

#### fd leak: presentation stops after ~9 minutes (fixed in `g77-4p`)
FF VI froze after 552 s of play on `4o`; Eden's log: `AcquireNextImage: vkAcquireNextImageKHR returned
VK_ERROR_OUT_OF_HOST_MEMORY`. The error comes from the driver's `vkAcquireImageANDROID`: importing the release
fence `dup()`s the sync_file fd, and that fails with EMFILE. The kbase CPU sync type (`panvk_physical_device.c`)
kept the dup in a waiter that was freed only by a later import or by destroy; a completed wait, reset, signal,
re-arm (`panvk_kbase_sync_set_pending`) or move dropped the pointer without closing the fd. One fd per presented
frame: 32,768 (the Android RLIMIT_NOFILE) / 60 fps ≈ 9.1 min. `4p` frees the waiter on every path that drops the
payload. 12-minute FF VI soak on `4p`: 59.96 fps at the end, Eden overlay 60.0, no acquire errors.

#### Push-descriptor overflow: Sea of Stars crash (fixed in `g77-4r`)
Sea of Stars crashed ~4 min into its opening: SIGSEGV in `__memcpy` from `copy_memory_to_image_raw`
(`vkCmdCopyBufferToImage`), reading past the top of Eden's VulkanWorker stack. `meta_compute_start()` saves push set 0 into
`desc_storage[MAX_PUSH_DESCS]` on the stack and `meta_compute_end()` copies it back; the count was larger than the array.
A logging build (`4q`) showed Eden pushing layouts with 34 and 37 internal descriptors (25 and 27 bindings; a
combined image-sampler is a texture plus a sampler descriptor), while `struct panvk_push_set` and the meta save
area held 32. `4r` adds `MAX_PUSH_SET_DESCS = 4 × maxPushDescriptors` for that storage. Sea of Stars then plays
through the opening into the first area: 59.8 fps, p99 16.71 ms, GPU 59 %.

## The Legend of Zelda: Link's Awakening (2026-12-07)
Handheld 1.0x (720p), High Performance mode. Bench: `harness/run_la_bench.sh <label> [cfg]` loads the Autosave
slot (Mabe Village, made on 2026-12-07) and walks around the village for 30 s.

| Driver | Scene | FPS avg | p50 ms | p99 ms | GPU load |
|---|---|---|---|---|---|
| PanVK `4t` | intro (beach, Marin) | 56.65 | | 33.37 | 39 % |
| PanVK `4t` | Marin's house | 58.58 | | 33.36 | 67 % |
| PanVK `4t` | **Mabe Village** | **37.24** / 38.16 / 36.81 | 33.35 | 33.4 | 67–74 % |
| stock Arm r32p1 | **Mabe Village** | **43.74** | 16.69 | 33.4 | 65 % |

Hardware counters (`tools/malicnt`, 10 s while walking, `results/counters/la-village-*.bin`), per frame:

| per frame | PanVK `4t` (37.2 fps) | stock (43.7 fps) |
|---|---|---|
| GPU_ACTIVE | 16.1 M cycles (~19.3 ms at 836 MHz) | 13.1 M cycles (~15.7 ms) |
| fragment (FRAG_ACTIVE, all 9 cores) | 111 M | 83 M |
| quads rasterised | 12.4 M (~54 full 720p screens) | 14.8 M |
| FMA / CVT warp instructions | 25.3 M / 19.6 M | 26.5 M / 19.1 M |
| EXEC_STARVE_ARITH | 158 M | 124 M |
| LS_MEM_READ_SHORT | 5.0 M | 4.4 M |

The village is fragment-bound on both drivers, and stock also falls short of 60 (it alternates 16.7 / 33.3 ms
frames). PanVK spends ~33 % more fragment time for the same instruction mix, and its cores are starved more.
Shader stats (`BIFROST_MESA_DEBUG=shaderdb`, `results/counters/la-shaderdb-4t.txt`): 42 of 112 fragment shaders
use 40–56 registers and so run at half occupancy. The heaviest (~1,100 instructions) are load/store-bound:
35 `LD_PKA` constant-buffer loads with runtime-computed offsets (indexed arrays), which UBO pushing can't fold.

Tried: `PAN_OCC_SPILL=N` (builds `4u`/`4v`, `debug.mesa.pan.occ.spill`, off by default) spills fragment shaders
whose register demand is at most 32+N down to 32 registers for full occupancy. With N=16 the big shaders fit
(29 registers, 2 threads) but need 26 spills / 47 fills (estimated load/store cost 35 → 98 cycles), and the GPU
faults (DATA_INVALID_FAULT in a fragment job) seconds after the device TLS grows. Not pursued further: the load/store
cost likely outweighs the occupancy gain. Next ideas: per-pass breakdown of the frame, and a game patch for the
tilt-shift depth-of-field blur.

## Stock driver + big-core pinning (`tools/stockpin`, 2026-12-07)
Eden pins `CPUCore_0..3` to CPU cores 0–3 (`src/core/cpu_manager.cpp`, "aimed specifically for Snapdragon 8
Elite"). On the Dimensity 1100 those are the Cortex-A55 little cores. Thread sampling in Link's Awakening on
the stock driver showed `CPUCore_0`, `VulkanWorker` and Arm's `mali-cmar-backend` thread on cpu1–3. The tuned
PanVK driver already re-pins Eden's threads to the A78s; `stockpin` does the same for the stock driver: a 10 KB
pass-through Vulkan HAL module that adrenotools loads as a "custom driver", which starts the pinning thread and
returns the vendor driver's device unchanged. Eden's per-game configs (`config/custom/<title id>.ini`,
`[GpuDriver] driver_path`) select it for the games where stock wins.

| Title / scene | PanVK `4t` | stock | stock + `stockpin` |
|---|---|---|---|
| Untitled Goose Game, garden | 55.1 / 55.6 / 56.1 | 58.75 / 58.81 | **59.83 / 59.96** (p99 16.71 ms) |
| Link's Awakening, Mabe Village (update 1.0.1) | 37.2 | 46.2 | **47.3** |
| SMB Wonder, Flower Kingdom opening | 34–36 | 37.5 / 43.7 | **40.7 / 42.2** |

CPU clocks: during SMB Wonder the A78 cluster (cpu4–6) drops to 700–900 MHz between bursts; cpu7 is a separate
domain. Tried from the shim (`debug.stockpin.*`): `uclamp_min` 512 (accepted by the kernel, clocks unchanged:
MediaTek's governor ignores it, 41.2 fps); SCHED_IDLE spinners on cpu4–7 (clocks pinned at 2.6 GHz but 30.9 fps,
GPU load drops to 42 %: the power budget takes it from the GPU); one spinner on cpu7 or cpu6 (42.3 / 42.1). The
SMB Wonder and LA frame pattern (16.7 ms frames with a 33 ms frame every 4–5 frames, and runs of 33 ms) is not
set by CPU clock or by shader compilation (async shaders: 41.6).

## Driver `rp4-g77-4x`: constant texture handles from FAU (2026-12-07)
Goose was slower on PanVK than on stock even though its fragment shaders run at full occupancy (45 of 46 use
≤ 32 registers, `results/counters/goose-shaderdb-4t.txt`), so occupancy isn't the general gap. Its heaviest
shaders were CVT-bound: 155 of 704 and 159 of 544 instructions were `MOV.i32`. Most of them set up texture
instructions: Valhall's `TEX_*` take a 64-bit descriptor handle as one aligned register pair or 64-bit FAU
slot. Eden's handles are constants (e.g. `0x08020803, 0`), but constant lowering put the two halves in separate
places (one FAU word, one immediate), so every texture instruction got `MOV r14, u5.w1; MOV r15, #imm`.
`4x` places constant handle pairs into one aligned FAU slot that the instruction reads directly.

| | `4t` | `4x` |
|---|---|---|
| Goose shader A / B (instructions, est. cycles) | 704 / 13.2, 544 / 10.8 | 637 / 11.1, 457 / 8.8 |
| Goose, PanVK | 54.6 / 55.1 / 55.6 / 56.1 | **57.0 / 57.6 / 57.8** |
| Bowser's Fury | 57.0–57.5 | 57.2 / 57.6 / 57.7 / 57.8 |
| Link's Awakening, village (update 1.0.1) | 39.2 | 39.5 |
| SM3DW map / 1-1 | 59.89 / 59.87 | 59.77 / 59.96 |

The first version (`4w`) applied this to every instruction with a split 64-bit source; Link's Awakening then
crashed in-game ~26 s after boot (bad data from a memory instruction). `4x` restricts it to texture
instructions; no GPU faults in any run. Goose still prefers the stock driver + `stockpin` (59.9).

## Speed limit 200 % for 30-capped Unity games (2026-12-07)

Tinykin and Pokémon BD hold a steady 33.3 ms frame time with the GPU well under 100 %: the games present every second
vsync. In Eden, `Core.speed_limit` scales only the emulated vsync rate (`Conductor::GetNextTicks`, 100/speed_limit).
With `sync_core_speed=false` the guest clock (CNTPCT) is not scaled. A game that times its logic by the real clock
(Unity `deltaTime`) and waits for 2 vsyncs then renders 60 fps at normal game speed.

Game speed checks:
- Tinykin: same walk into the Ridmi trigger at 100 % and 200 %; 0.1 s after the trigger the time-based dialog text is
  at the same point ("You're final!" vs "You're fina"). At 2× logic it would have finished the line.
- Pokémon BD: screen recording of the fade and camera move into the Rowan scene after the same A press: 2.1 s at both
  100 % and 200 % (box appears at frame 27–28 of a 10 fps sampling in both). Play time on the save screen counts real
  minutes.

| Run | Driver | Speed limit | fps avg | p99 ms | GPU % | Notes |
|---|---|---|---|---|---|---|
| tinykin-4t | PanVK `4t` | 100 | 29.99 | 33.4 | 47 | baseline |
| tinykin-sl200 | PanVK `4t` | 200 (global) | 57.11 | 33.36 | 84 | |
| tinykin-pg200 | PanVK `4x` | 200 (per-game ini) | 57.58 | 33.37 | 89 | per-game config takes effect |
| tinykin-pg200-stock | stock + `stockpin` | 200 | 59.80 | 16.70 | 52 | dialog scene |
| tinykin-pg200-stock-walk | stock + `stockpin` | 200 | **59.80** | 16.70 | 54 | gameplay, walking after the dialog |
| pbd intro | PanVK | 100 | 30.0 | | 39 | earlier survey |
| pbd-room-pg200-4x | PanVK `4x` | 200 | **49.38** | 33.38 | 77 | bedroom, walking (first visit) |
| pbd-room-pg200-stock | stock + `stockpin` | 200 | 40.10 | 66.71 | 69 | bedroom after Continue |
| pbd-room-4x | PanVK `4x` | 200 | 46.58 | 50.03 | 78 | `run_pbd_bench.sh` (after Continue) |

Per-game configs: `configs/per-game/0100A73016576000.ini` (Tinykin: speed 200 + stock `stockpin` driver) and
`configs/per-game/0100000011D90000.ini` (BD: speed 200, global PanVK). The global speed limit stays 100.
Not suitable for games whose logic is tied to frames or vsync (most Nintendo first-party games): they would run fast.

## GPU/thread timeline (`tools/gtl`, 2026-12-07)
New tool: `tools/gtl/gtl` samples, every 1 ms, the Mali front-end counters (GPU_ACTIVE, job slot 0/1/2 active cycles)
and every Eden thread's on-CPU time (`/proc/<pid>/task/*/schedstat`), with no root. `capture.sh` also grabs the
SurfaceFlinger present times. `gtl.py` prints an ASCII timeline; `perframe.py` groups the data by frame interval.

Link's Awakening, Mabe Village, walking (2 s captures, `results/gtl/la-*.bin`):

| | stock + `stockpin` (49.8 fps in window) | PanVK `4x` (40.6 fps) |
|---|---|---|
| GPU busy (GPU_ACTIVE / 836 MHz) | 70 % | 76 % |
| GPU active per presented frame | ~14 ms | ~18.7 ms |
| GPU idle in gaps > 1 ms | 47 ms of 2000 | 70 ms of 2000 |
| 16.7 ms intervals: GPU ms | 12.0 | 14.1 |
| 33.3 ms intervals: GPU ms | 22.3 | 24.0 |
| busiest threads | GPU 28 %, CPUCore_0 27 %, mali-cmar-backend 24 %, VulkanWorker 16 % | VulkanWorker 29 %, CPUCore_0 22 %, GPU 20 % |

- No CPU thread is saturated. The GPU's duty cycle is the same in 16.7 and 33.3 ms intervals, so the dropped frames
  are frames whose GPU work (active + gaps) doesn't fit in 16.7 ms.
- Stock: ~25 % of GPU time is lost to sub-millisecond gaps between dependent jobs (job slots idle between passes).
  Its CPU-side dependency handling runs in Arm's `mali-cmar-backend` thread (24 % CPU).
- PanVK: the frame starts with 3–5 ms of GPU idle while `VulkanWorker` records and submits (12 ms of VulkanWorker CPU
  in the 33 ms intervals), then a ~10 ms solid fragment block, then a tail of small passes at ~50–60 % duty. Even with
  perfect feeding its ~18.7 ms of GPU work per frame is over budget (fragment cost, see above).
- Both drivers end the frame with a chain of small post-processing passes. A community mod removes the tilt-shift/DoF
  blur by replacing `romfs/region_common/shader/postprocess.bfsha`, a modified copy of Nintendo's shader archive. We
  won't download modified game files. Building our own would mean extracting the 6.3 GB NSP and editing Maxwell shader
  binaries inside a bfsha archive; parked.

## In-driver CPU profiler and builds `4z` / `5a` (2026-12-07)
`debug.mesa.panvk.prof=<thread prefixes>` (driver build `4y`+) samples the named threads in-process: one
per-thread CPU-time timer each, a SIGPROF handler that records pc, lr and the frame-pointer chain, then a dump with
`/proc/self/maps`. `tools/prof/symbolize.py` resolves it against the unstripped driver and Eden's
`libyuzu-android.so` (53 K exported symbols). The kernel's CPU-time timers tick at 250 Hz, so 15 s gives ~1,000
samples per busy thread. No root and no debuggable app needed.

Bowser's Fury, PanVK `4y`, 15 s (`results/prof-bf-4y-symbolized.txt`):
- `VulkanWorker` (Eden's command recording thread): 38 % in `vkQueueSubmit`, of which **21 % was
  `kbase_kmod_jm_clean_imports`**: a full `DMA_BUF_IOCTL_SYNC` of every host-visible buffer (Eden's upload buffers)
  on every submit, because the ION system heap was allocated CPU-cached and the GPU doesn't snoop. 22 % in
  `prepare_push_uniforms` (UBO push reading Eden's constant buffers).
- `GPU` (Eden's GPU command processor): Eden code (DmaPusher, Maxwell3D, buffer/texture cache); the driver is ~1 %.
- `CPUCore_0`: 74 % guest code. Eden's logging (`Common::Log::FmtLogMessageImpl` + liblog) is ~7 %.

Builds:
- `4z`: HOST_COHERENT buffers without WB_MMAP come from ION uncached (write-combined CPU mapping, like the
  system-uncached heap on CSF), so they no longer need the per-submit clean. `VulkanWorker` CPU −16 %.
- `5a`: the UBO push copies each UBO's used span once with wide loads instead of one 4-byte read per word.

| Run | `4x` | `4z` | `5a` |
|---|---|---|---|
| Bowser's Fury opening | 57.5–57.8 | **58.89 / 59.06 / 59.03** | 58.81 / 58.92 |
| Pokémon BD bedroom (200 %) | 46.6 | 47.9 / 48.5 | |
| Link's Awakening village (PanVK) | 41.3 | 41.75 | |

BF is now GPU-bound (90 % busy, `results/gtl/bf-4x.bin`): ~14.3 ms of GPU work per 16.7 ms frame plus a
1.5–3 ms gap at each frame start while Eden's `GPU` thread and `VulkanWorker` produce the first batch.

Pokémon BD (`results/counters/pbd-room-4z.bin`, driver stats `debug.mesa.panvk.rp4.prof=1`): ~85 render passes,
~160 compute/transfer batches and ~450 kbase atoms per frame; 1,040 atom-allocation stalls per second (kbase allows
256 atoms in flight per context). The GPU is 76 % busy with the idle time spread across hundreds of sub-ms hand-offs
between dependent atoms.

### Regression sweep on `5a` (2026-12-07, `harness/sweep.sh`)
`4z` changed how host-visible memory is mapped (write-combined), so every passing PanVK title was re-checked
(20–30 s, screenshots checked for rendering):

| Title | fps | p99 ms | Notes |
|---|---|---|---|
| SM3DW 1-1 | 59.96 | 16.72 | `run_sm3dw_play.sh` |
| ANIMAL WELL | 59.82 | 16.72 | |
| Celeste | 59.86 | 16.70 | |
| FINAL FANTASY IV | 59.96 | 16.70 | airship scene |
| FINAL FANTASY VI | 59.96 | 16.69 | max 16.7 ms; the 20 s sweep run (57.2) caught a load hitch |
| Sea of Stars | 59.69 | 16.74 | new-game prologue (Great Archives) |
| Stardew Valley | 59.63 | 16.69 | farmhouse |
| The Alto Collection | 59.96 | 16.69 | |

## Super Mario Bros. Wonder on PanVK: builds `5b` / `5d` (2026-12-07)
On `5a`, PanVK beat stock + `stockpin` in SMB Wonder for the first time: **43.18 / 43.05 / 42.95** vs 40.7 / 42.2
(Flower Kingdom opening, `harness/run_smbw_bench.sh`, rendering correct). The gtl timeline (`results/gtl/smbw-5a`)
shows no saturated stage: GPU 68 % busy, `VulkanWorker` 35 %, `GPU` 21 %, guest cores 11–16 %. Frames go
33/17/17 ms (~23 ms per game frame) and the GPU idles while `VulkanWorker` records and submits, so that thread's
latency is on the critical path.

Profile of `VulkanWorker` on `5a`: ~70 % in `KBASE_IOCTL_JOB_SUBMIT` kernel time (one ioctl per atom, ~22 K/s).

- `5b`: atoms are queued and sent as one multi-atom `JOB_SUBMIT` per `vkQueueSubmit()` (also flushed before any
  wait and when the 256-atom table fills). Job ioctls 22 K/s → 1.3 K/s. fps 42.74 / 42.83: no change on its own.
  The re-profile showed why: the per-atom kernel cost stays (the batched ioctl is still 15.5 % of the thread), and
  **15.5 % now sat in `memcpy` under `prepare_push_uniforms`**, reading Eden's constant buffers back from
  write-combined memory for the UBO push.
- UBO push off (`debug.mesa.panvk.ubo.push 0`) for comparison: **38.4**, so pushing is still worth ~4.5 fps on the GPU.
- Driver counters: 220 K UBO range copies/s (~10 per draw, avg 329 B), so the cost is per-read DRAM latency, not
  bandwidth. 48 % of the copies repeated a range copied within the previous 16.
- `5d`: per-thread 128-slot cache of the last copied range per UBO address, valid until the next queue submit (the
  app can only reuse memory a recorded draw reads after that draw's submit has completed). Copies 220 K/s → 139 K/s,
  98 K/s cache hits.

| SMB Wonder, PanVK | fps | GPU % |
|---|---|---|
| `5a` | 43.18 / 43.05 / 42.95 | 76 |
| `5b` (batched submit) | 42.74 / 42.83 / 42.87 | 76 |
| `5b`, UBO push off | 38.42 | 78 |
| `5d` (batched submit + UBO copy cache) | **43.86 / 43.95** | 74–76 |
| `5d`, batched submit off | 43.34 / 43.58 | 72 |
| stock + `stockpin` (previous per-game choice) | 40.7 / 42.2 | |

Regression set on `5d` (`harness/sweep.sh`, 20 s each; screenshots checked):

| Title | fps | Notes |
|---|---|---|
| Bowser's Fury opening | **59.77 / 59.76** | p99 16.71 ms, GPU 90 %. `5a` was 58.8–58.9: the UBO cache shortens the frame-start gap |
| SM3DW 1-1 | 59.96 | |
| Pokémon BD bedroom (200 %) | 49.03 | |
| ANIMAL WELL / Celeste / FF IV / Sea of Stars / Alto | 59.86 / 59.91 / 59.96 / 59.86 / 59.96 | |
| Stardew Valley | 59.21, 59.54 | one 83–100 ms load frame |
| FINAL FANTASY VI | 55.8 / 56.5 / 57.1 | the 20 s sweep window catches a scene load (frames of 133–517 ms at 5–8 s) on every build, `5a` too (57.2); steady-state FF VI was 59.96 |

Kernel atoms per frame, next step. The driver's per-site counters showed ~290 compute atoms per frame against
~72 render passes. Upstream PanVK JM closes the batch after every dispatch, so each dispatch (including every
`vk_meta` buffer/image copy) becomes its own atom. Logging who opens the non-render batches
(`__builtin_return_address` in `cmd_open_batch`) gave: `cmd_dispatch` 46 %, `vkCmdBeginQuery` 27 %,
`vkCmdResetQueryPool` 27 %.

- `5e` (skip a join atom when one side has already completed): only 89 of 5,856 joins/s qualified. No gain, dropped.
- `5f`: a direct dispatch recorded right after another dispatch, with only barriers in between, reopens that
  batch. Each barrier becomes a cache-flush job (LS clean + invalidate, other caches invalidate) with the job-barrier
  bit. Barriers that wait on fragment work still split. 62 % of dispatches merge; the rest follow a fragment wait.
- `5g`: occlusion-query begin no longer writes a zero (the reset kernel already zeroes the report, and host reset
  now does too), so it no longer creates a batch of its own. That zero write also ran on the compute slot unordered
  with the render pass counting into the same report.

| SMB Wonder, PanVK | fps | driver stats |
|---|---|---|
| `5d` | 43.86 / 43.95 | batches 17.5 K/s, alloc stalls ~900/s |
| `5e` (join skip) | 43.64 / 43.74 | |
| `5f` (dispatch merge) | 45.74 / 45.33 / 45.40 / 45.45 | batches 16.6 K/s |
| `5g` (+ occlusion begin without a batch) | **46.47 / 46.92** | batches 14.0 K/s, submit 552 → 276 ms/s, alloc stalls 433/s |

- `5h`: query resets. After `5g`, the remaining non-render batches came from `cmd_dispatch` and from
  `vkCmdResetQueryPool`. A flush counter showed every pending reset was flushed by a draw: Eden resets queries
  inside render passes. The old path closed the render-pass batch there, which costs an extra fragment job (tile
  write-back and reload) per reset, then put the clear in a batch of its own. Now the clear goes into the open
  render-pass batch's vertex chain, which finishes before that batch's fragment job counts, unless one of the reset
  queries already ended in that batch. Batches 14.0 K/s → 11.8 K/s.

| SMB Wonder, PanVK | fps |
|---|---|
| `5g` | 46.47 / 46.92 |
| `5h` (resets folded into the render pass) | **48.34 / 48.23** (GPU 77 %) |

Regression set on `5g` and `5h` (screenshots checked):

| Title | `5g` | `5h` |
|---|---|---|
| Bowser's Fury opening | 59.77 / 59.89 | **59.96** (max 16.75 ms) / **59.89** |
| SM3DW 1-1 | 59.93 | 59.96 |
| Pokémon BD bedroom (200 %) | 50.83 | **51.78** |
| Link's Awakening village, PanVK | 42.82 (stock + `stockpin` 47–48.6) | not run (device went offline) |
| ANIMAL WELL / Celeste / FF IV / Sea of Stars / Stardew / Alto | 59.96 / 59.91 / 59.96 / 59.96 / 59.63 / 59.96 | 59.96 / 59.96 / 59.96 / 59.77 / 59.63 / 59.96 |
| FINAL FANTASY VI (sweep window with the scene load) | 56.57 | 56.52 |

SMB Wonder's per-game config now uses the global PanVK driver (the stockpin override is kept on the device as
`010015100B514000.ini.stockpin`).

## Link's Awakening: flashing (dark frames) fixed (2026-12-08)
Reported by the owner: flashing and artifacts in Link's Awakening. Reproduced with screen recordings of the Mabe
Village walk (`REC=1 harness/run_la_bench.sh`, 25 s) and `tools/flashcount.py`, which counts single-frame
brightness dips or spikes (> 25 luma against both neighbours). In a dark frame the 3D scene is at ~⅓ brightness
(mean luma 150 → 48) while the HUD hearts are unchanged (95 → 85). The game's tone-map ran with a wrong
auto-exposure value; the HUD is drawn after it.

| Config (LA village walk) | fps | flashes per 100 frames |
|---|---|---|
| PanVK `5h3`, async GPU on (global default) | 46.9 | 4.5 |
| PanVK `5a` / `5d` / `5f` | 40.9 / 39.9 / 44.0 | 1.0 / 4.0 / 3.4 |
| stock + `stockpin` (old per-game choice) | 46.0 | 3.2 |
| `5h3` + reactive flushing on | 44.7 (stock) | 3.8 |
| `5h3` + GPU accuracy High | 42.1 | 13.9 (stock + High froze at spawn) |
| `5h3` + DMA accuracy Safe / buffer history / sync memory ops | 43.0 / 42.9 / 44.0 | 6.1 / 4.5 / 4.3 |
| `5h3` + async presentation off | 39.9 | **0** |
| `5h3` + **async GPU emulation off** | 43.0 | **0** |
| **stock + `stockpin` + async GPU emulation off** | **48.75**, 46.3 | **0** |

The stock driver flashes too, so this isn't a driver bug. It comes from Eden's asynchronous GPU emulation: the
exposure the game computes on the GPU is occasionally consumed out of step. With synchronous GPU emulation it never
happens, and fps doesn't drop (stock + `stockpin` 48.75 vs 46–48 with async). LA's per-game config
(`configs/per-game/01006BB00C6F0000.ini`) is now stock + `stockpin` with async GPU emulation off.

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

**Firmware attempt (owner's Firmware 18.1.0 dump, 229 NCAs → `nand/system/Contents/registered`, chmod 664 so
Eden can open them):** MK8D still crashes identically (~25 s) and Eden still synthesizes the stub archives.
`harness/nca_keygen.py` shows why: 95 of the 229 NCAs — including MiiModel (`0100000000000802`) — need
**`master_key_11`** (key generation of firmware 18.x), but the installed `prod.keys` stops at `master_key_10`
(firmware 17.x keys). Eden can't decrypt them, so it falls back to the stubs.

**Needed from the owner:** `prod.keys` re-dumped (Lockpick_RCM) from the Switch now on 18.x so it includes
`master_key_11` — or a firmware dump ≤ 17.0.1 matching the current keys. The firmware files are already in
place, so new keys alone should unblock MK8D.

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

## New titles: first survey pass (2026-12-08)
15 titles copied from the laptop and the Nextcloud backup to `/sdcard/Games/switch` (updates in `updates/`).
`harness/survey_new.sh`: boot, 6 × A (a software keyboard gets a name typed in), 20 s bench with stick movement,
screenshots in `shots/sv-<pass>-<key>-*.png`. Driver `5h3` (Paper Mario rerun on `5i`).

| Title | Where the generic input ended | fps | GPU % | Notes |
|---|---|---|---|---|
| FF I / II / III | name entry | 59.96 | 10 | gameplay pass needed |
| FF V | opening scene | 59.96 | 38 | ✅ |
| FF VII | title menu | 59.96 | 16 | |
| FF VIII Remastered | load menu | 59.96 | 21 | |
| Cat Quest | opening scene | 59.96 | 12 | ✅ |
| BLANC | opening cutscene | 27.31 (p99 83 ms) | 93 | GPU-bound; 30 fps game |
| Hades | first room (gameplay) | 58.22 (p99 33 ms) | 81 | |
| Kirby and the Forgotten Land | "connect online?" dialog | 59.96 | 20 | 30 fps game |
| Paper Mario: The Origami King | crash (`5h3`) / loading stall (`5i`) | — | — | see below |
| Pokémon: Let's Go, Pikachu! | controller select | 59.96 | 20 | "Controller type 3 is not supported" |
| Octopath Traveler | traveler select | 29.98 | 32 | game's 30 cap |
| Animal Crossing: NH | birthday entry (intro) | 18.35 | 89 | GPU-bound; 30 fps game |
| LEGO Horizon Adventures | — | — | — | needs `master_key_11` |

**Paper Mario: The Origami King, compiler crash (fixed in `5i`).** SIGSEGV (SEGV_ACCERR) in the `VkPipelineBuild`
thread, `bi_opt_push_ubo+1124`. From the registers: a UBO load with the constant offset 0xe8000010
(`x21`). `bi_analyze_ranges` skips words ≥ 4096, but the rewrite loop calls `BITSET_TEST(pushed, offset / 4)`
unchecked, 0x7400000 bytes past the 64 KiB array. Fix: `bi_is_pushable_ubo` rejects offsets ≥ 64 KiB, so the
load stays a real UBO load. With `5i` the game gets through the intro cutscene but then sits on a loading screen with
all emulator threads idle. The stock driver does the same, so that part is not the driver.

**Correction: global speed limit.** `harness/title.sh` set the global `Core.speed_limit` to 200 during the Tinykin
work (2026-12-07) and it was never set back. Every run since then had a 200 % limit. Titles at 60 fps are
unaffected (the presentation blocks at the display's 60 Hz). Re-measured at 100 % (`5i`):

| Title | 100 % | 200 % | Notes |
|---|---|---|---|
| SMB Wonder (Flower Kingdom opening) | 42.49 / 43.11 | 47.76 / 47.82 (per-game) | 400 %: 49.23, unlimited: 48.77 / 48.89 |
| LA (Mabe Village, stock + `stockpin`, async GPU off) | 50.21 | 48.75 / 46.3 (earlier) | |

SMB Wonder's logic advances per frame and output can't exceed 60, so a higher limit only lets emulation catch up
after a slow frame; the game can't run fast. It gets a per-game 200 % (`configs/per-game/010015100B514000.ini`);
400 % and unlimited are within noise of it. The global limit stays 100 %.

## Animal Crossing: New Horizons — register spilling (driver `5k`, 2026-12-08)
Animal Crossing crashes on the stock driver (SIGSEGV in Eden's `VulkanWorker`, null pointer), so it runs on PanVK.
On `5i` the intro (Nook Inc. counter) ran at 18.2–18.4 fps with the GPU 89 % busy. The game runs at 30 on Switch.

Hardware counters (`results/counters/acnh-nook-5i.bin`, 8 s): fragment job slot busy 98 % of GPU time; per frame
~112 M FMA warp instructions (LA village: 25 M), 37 M attribute instructions, and EXEC_INSTR_DIVERGED ≈ FMA count.
Shader stats (`BIFROST_MESA_DEBUG=shaderdb`, `harness/acnh_sdb.sh`, Eden's and Mesa's pipeline caches off):
~20 big fragment shaders (900–1,300 instructions) use 55–64 registers (one thread per core) and still spill
9–37 values each; they are load/store-bound (61–144 cycles, vs ~22 FMA cycles). The spilled values are mostly
FMA results computed early and used late (453 of 650), plus loop-carried phis; none are rematerializable.

The SSA spiller is given `k = 64 − reserve`, where `reserve` (8, an rp4pro change from the earlier `4x` work) leaves
room for the spill pass's parallel copies; LCRA then allocates the result. New knob `PAN_SPILL_RESERVE`
(`debug.mesa.pan.spill.reserve`):

| reserve | fps (Nook counter, 15 s) | GPU % | fragment spills : fills (sum over 209 shaders) | Σ static cycles |
|---|---|---|---|---|
| 8 (old) | 18.17, 18.30 | 89 | 647 : 693 | 2021 |
| **4** | **30.03, 29.95** | 52–55 | 528 : 676 | 1886 |
| 0 | 29.98 | 53 | 415 : 625 | 1724 |

Same scene, identical rendering (`shots/acnh-5j-r*.png`). The static stats don't explain a 2.8× drop in GPU time
per frame (49 → 18 ms), so the win is dynamic (likely spills inside a hot loop in one of the big shaders); 30 is the
game's own cap. `5k` makes 4 the default. A new driver build changes the pipeline-cache UUID, so cached binaries are
recompiled with the new setting.

## BLANC — native subgroup shuffle (driver `5m`, 2026-12-08)
BLANC (a 30 fps game on Switch) ran at 26–28 fps on `5k`, GPU 92–94 % busy, both in the opening cutscene and in
gameplay (the wolf cub in the snow: 26.06, median frame 33.4 ms, p99 66.7 ms). No register spills. Counters
(`results/counters/blanc-5k.bin`): ~900 K triangles per frame, CVT instructions 2.3× FMA, divergent-instruction
counter about as high as total FMA+CVT. Shader stats: the hottest fragment shaders (~950 instructions) were
**SFU-bound** (21.9 cycles vs 11.6 FMA).

Disassembly of the hottest one: 212 `BRANCHZ`, 72 `CLPER`, 18 `WMASK`, 18 `CLZ` around 19 texture fetches. In NIR these are
loops of `ballot` / `ufind_msb` / `read_invocation`: Mesa's `nir_lower_subgroups` `.lower_shuffle` turns every
subgroup shuffle into a loop that serves one lane per iteration (up to 16 iterations on a 16-wide warp). Eden emits
shuffles for Maxwell `SHFL` (the NVN compiler uses it for quad/derivative math). On Valhall (v9) `CLPER`, `CLZ`, the shifts and
`MUX` all issue on the SFU, so these loops were the bottleneck.

Valhall's `CLPER.i32` takes a per-lane lane index ("selects the value of A in the subgroup lane given by B"), so a
shuffle can be a single instruction. Change: on v9+, `.lower_shuffle = false` (plus `.lower_shuffle_to_32bit`) and
`nir_intrinsic_shuffle` → `CLPER.i32` (inactive lanes read 0). Knob `PAN_NATIVE_SHUFFLE` /
`debug.mesa.pan.native.shuffle` (`5m`: default on; 0 = old loop).

| BLANC opening cutscene (`harness/sdb.sh`, caches off, 15 s) | fps | GPU % | Σ fragment static cycles |
|---|---|---|---|
| `5l`, native shuffle off | 28.46 | 92 | 855 |
| `5l`, native shuffle on | **48.44** | 82 | 614 |

Rendering is unchanged (`shots/blanc-5l-ns0.png` / `-ns1.png`: same sketch lines and shading; the native run is
further into the cutscene because it runs faster). No crashes.

## Paper Mario: The Origami King and Pokémon Let's Go: input, not stalls (2026-12-08)
Both titles looked stuck in the first survey. The cause was the harness:
- `adb shell input keyevent` sends key down and up within a few ms. Paper Mario's "Press any button" (13 fps on
  PanVK, 24 on stock) and Let's Go's controller screen miss such taps. `harness/pad.sh a 0.4` holds the button
  through evdev and works on the first press. The earlier PM "stall after OpenSaveDataFileSystem" was a long first
  load. With held presses the game reaches the opening cutscene on both drivers.
- Let's Go only accepts single Joy-Con, Poké Ball Plus or handheld. Eden's Handheld type on player 1 still got no
  input (the handheld npad is a separate slot). **Player 1 = single right Joy-Con (`player_0_type=3`) works.** Bedroom
  gameplay on `5m`: **29.98 fps**, p50 33.36 ms, GPU 19 %: the 30 fps cap. Eden's controller type is global, so the
  setting was restored to Pro Controller.

Paper Mario (opening cutscene, `harness/run_pm_bench.sh`, 15 s):

| Driver / config | fps | p50 / p99 ms | GPU |
|---|---|---|---|
| stock, async GPU off | 24.73 | 33.36 / 100.1 | 56 % |
| stock, async GPU on (kept) | 25.8 / 25.24 / 25.25 | 33.36 / 100.1 | 47–55 % |
| stock, async on, 200 % speed limit | 26.21 | 33.36 / 100.1 | 62 % |
| PanVK `5m` | 12.12, mostly black frame | 83.4 / 200.2 | 79 % |

PM is a 30 fps game. On stock the frame times bunch (17/67/83 ms, `results/gtl/pm-stock-open`) with the GPU 60 %
busy and no CPU thread saturated; `GPUFencingThread` uses 63 % of a core.

PanVK title screen (12–13 fps, stock 26.7) counters per frame vs stock (`results/counters/pm-ab-base.bin`,
`pm-title-stock.bin`): fragment slot active 5.4x, `JS0_WAIT_FINISH` 108x, attribute-unit instructions 15x, blend
shader calls 28.7k vs 0. Shader-core fragment and compute activity per frame are close to stock's, so the
slots are "active" with idle cores. Ruled out, each with no fps change (`5n` diagnostics):
- Compute: the hottest dispatch (16x16 workgroups, 13.5 KB shared, 2952 groups, twice a frame) and the small
  64-wide one dropped entirely (`debug.mesa.panvk.rp4.skip.bin`): 13.2 / 13.0.
- Dispatch merging off (`rp4.cmp.merge=0`) 13.2; compute on JS1 (`rp4.js2=0`) 13.1.
- WLS sizing: 4 instances per core (1024 threads), as intended.
- TLS/WLS from native kbase memory instead of ION (`rp4.native.gpuonly=1`): 13.2.
- No GPU MMU faults (IRQ 395 at 0/s).
Left open (stock is 2x faster and renders correctly): blend shaders and the fragment-side wait.

## Paper Mario: download staging in uncached memory (2026-12-08)
On the stock driver PM ran 25.3–26.2 fps of its 30 cap with the GPU 55–60 % busy. `tools/gtl/gaps.py` on
`results/gtl/pm-stock-open` shows 519 ms of the 3 s capture in GPU-idle gaps of 10 ms or more. In those gaps
`GPUFencingThread` is on-CPU 96 % of the time and nothing else runs.

`stockpin` now has the same in-process sampler as PanVK (`debug.stockpin.prof=<thread prefixes>`,
`.prof.delay`, `.prof.secs`; output `files/stockpin-prof.txt`, symbolize with `tools/prof/symbolize.py`). For
`GPUFencingThread` (2,350 samples), 99.4 % is libc `memcpy` under
`FenceManager::ReleaseThreadFunc → BufferCache::PopAsyncBuffers → DeviceMemoryManager::WriteBlockUnsafe`: copying
GPU buffer downloads into guest memory. utime 68 %, stime ~0 (no page faults).

The stock driver's host-visible memory types (`tools/stockpin` test program, 32 MB `memcpy` reads, A78 cores):

| Type | Flags | Read bandwidth |
|---|---|---|
| 0 | DEVICE_LOCAL, HOST_VISIBLE, HOST_COHERENT | **0.68 GB/s** (uncached) |
| 1 | DEVICE_LOCAL, HOST_VISIBLE, HOST_CACHED | **12.3 GB/s** |

Eden asks VMA for HOST_CACHED | HOST_COHERENT download memory. Each type misses one bit, VMA takes the first
(type 0), and every downloaded byte is read uncached. PM downloads ~490 MB/s in the opening. Eden never
invalidates download buffers (it treats them as coherent), so reordering the types alone would return stale cache
lines.

Fix (`tools/stockpin/cachedl.cpp`, in `Stock-Mali-bigcore-pin-4`, on by default, `debug.stockpin.cachedl=0`
turns it off): the shim wraps `GetInstanceProcAddr` / `GetDeviceProcAddr`.
- It reports type 1 as coherent, so downloads land there.
- It records the ranges that copy commands write into that memory.
- At `vkQueueSubmit` it attaches those ranges to the timeline value the submit signals.
- It invalidates them inside `vkGetSemaphoreCounterValue` / `vkWaitSemaphores` / fence waits, before Eden sees
  the value.

Counters over the run: 0 untracked submits, 0 storage-buffer bindings of that memory, 0 fallbacks.

| PM opening, stock driver | fps | p50 / p99 ms | GPU | `GPUFencingThread` | GPU idle gaps ≥ 10 ms |
|---|---|---|---|---|---|
| `pin-2`/`pin-3` (uncached downloads) | 25.72 / 25.43 | 33.36 / 100.1 | 55 % | 67 % of a core | 25, 519 ms in 3 s |
| `pin-4` (cached + invalidate) | **30.0** | 33.36 / **50.05** | 65 % | 6.6 % | **0** |

Screenshots (`shots/pm-cachedl1.png` vs `pm-sp3-prof.png`) render identically. After the opening dialogue (12 held A
presses) the screen goes black at 0 fps for 5+ minutes with `CPUCore_0` busy. This happens on `pin-4` with the fix
off as well (`shots/pm-nocdl-play*.png`), so the fix doesn't cause it.

**The black screen is an NCE fault loop.** The shim sampler on the hung game (`CPUCore_0`, 4,998 samples) shows
61 % self time at the entry of `ArmNce::GuestAccessFaultSignalHandler` (kernel signal-delivery cost lands on the
handler's first instruction), 34 % in guest code, and ~5 % in `Memory::InvalidateNCE` →
`HeapTracker::DeferredMapSeparateHeap`. `munmap`/rebuild time is negligible, so it isn't heap-map thrashing. The
guest re-faults on an access that `InvalidateNCE` reports as handled. Dynarmic doesn't use host page faults for
guest memory:

| PM, stock `pin-4` | NCE | Dynarmic (per-game `cpu_backend=0`) |
|---|---|---|
| Opening cutscene | 30.0 / 29.84 | 28.45, 29.95 |
| After the opening dialogue | black, 0 fps (5+ min) | festival town (`shots/pm-final-play3.png`) |
| Town, standing / walking | — | 27.58 / 29.08 |
| Castle cutscene (camera on Peach's Castle) | — | 23.95 (GPU 77 %, 50 ms frames need 52 ms of GPU) |

PM's per-game config is now stock `pin-4` + Dynarmic. One launch crashed with a SIGSEGV in
`HID::NPad::ControllerUpdate` called from `VirtualGamepad` motion input on the UI thread, before the game
started: an Eden startup race with the motion sensor. A relaunch was fine.

Other stock-driver titles on `pin-4`:
- Link's Awakening, Mabe Village: 49.72 vs 50.21 on `pin-2` (no change; its fence thread is at 2 %). It stays
  on `pin-2`.
- Kirby (never tried on stock before) crashes in the stock driver ~45 s after boot: SIGSEGV, null deref at
  `libGLES_mali.so+0x6bf7a4` on `VulkanWorker`. It crashes the same way with `debug.stockpin.cachedl=0`, so the
  shim isn't the cause. Kirby stays on PanVK. After the crash, Eden relaunched the last game (ANIMAL WELL), and the
  harness kept pressing A in it (no save was touched).

Other titles: `GPUFencingThread` is 0–3 % in every other capture (`results/gtl`), so PM is the one title with heavy
downloads. PanVK exposes its own memory types (not checked yet).

## Link's Awakening: a serial chain, not one saturated stage (2026-12-08)
Shim sampler on Mabe Village (stock `pin-4`, async GPU off, 20 s, 49.6 fps). Each thread's CPU per frame:

| Thread | ms per frame |
|---|---|
| Eden `GPU` (command processing) | 3.1 |
| `CPUCore_0` (guest, 83 % guest code) | 3.0 |
| `mali-cmar-backend` (driver submit) | 2.8 |
| `VulkanWorker` (61 % in the driver) | 1.75 |
| GPU | 12 (16.7 ms frames) |

None of these threads is near saturation. In the `GPU` thread, 40 % is the indirect-draw macro fallback, ~6 % CPU BCn
decoding (Mali has no BC formats), and ~6 % each in texture-cache insert / join / upload. Slow frames (about 1 in 5,
irregular) are frames where this serial chain goes past 16.7 ms. Settings that don't change it:

| LA, Mabe Village | fps |
|---|---|
| baseline: stock `pin-2`, FIFO, shim mask `f0` | 50.21 / 49.84 |
| `pin-4` (cached downloads) | 49.72 / 49.56 |
| Mailbox / FIFO-relaxed | 49.67 / 49.54 |
| shim pins hot threads to all 8 cores (`mask ff`) | 42.79 |
| shim pins to cpu4–6 only (`mask 70`) | 50.07 |

The A78 cluster sits at 1.74 GHz while LA runs (cpu7 at 2.6). Holding it at 2.6 GHz with spinners was already
shown not to help (CPU-clock section above). Getting LA to 60 at 720p needs Eden-side work: the indirect-draw macro
fallback, BCn decoding, and texture-cache churn.

## Hades: GPU-bound, not CPU-bound (2026-12-08)
The earlier "CPU-bound" call came from `CPUCore_0` using a full core. The in-process sampler
(`debug.mesa.panvk.prof=CPUCore_0`, 15 s, 3,612 samples) shows 98.3 % of that thread in guest code (NCE), and
**42 % of all samples on one guest PC** (9.5 % on a second): a spin-wait, not work. Eden host code is <2 %. With
Eden logging at `*:Critical`: 56.55 vs 57.15 at `*:Info` (no change).

| Run (first room, running + attacking, `5m`) | fps | p99 ms | GPU |
|---|---|---|---|
| 1.0x | 57.15 | 33.4 | 78 % |
| 0.5x (diagnostic only; target stays 720p) | **59.77** | 16.7 | 48 % |

Per combat frame (`results/counters/hades-5m-run.bin`): fragment slot 91 % of GPU time, shader cores 78 % busy,
~21.5 M quads rasterized (≈90 screens of alpha-blended layers), 17 M texture filter ops, CVT-pipe instructions
2.5x FMA. Fragment shaders are small (median ~1.5 cycles, mostly varying-bound); one 3,621-instruction shader (72.7 CVT
cycles, 64 texture ops) is the only large one. GPU clock ≈ 790 MHz from counters (DVFS controls are
system-only). Standing still holds 60.0 (`results/gtl/hades-5m-run`, GPU 69 %).

## Kirby: vertex spills are real register demand (2026-12-08)
Hottest IDVS varying shader (`kirby-hotvs`): 1,576 instructions, 318 cycles, all load/store-bound, 66 spills / 145
fills at 64 registers, 81 `load_ubo`s with the 128-word push (FAU) budget full. Tried on `5o`
(`debug.mesa.pan.vs.out.temps=0`: vertex outputs stored where written instead of lowered to temporaries and
stored at the end): varying spills 2,666 → 2,664, 29.81 fps (start point; 29.46 / 29.41 before). The pre-RA pressure
scheduler and `nir_opt_sink` / `nir_opt_move` already run. Kirby stays at 29.5–29.8 at the start point, 26–27 further in.

## `fast_gpu_time` and present-path knobs on the open titles (2026-12-08)
Eden's `[Renderer] fast_gpu_time` changes the GPU timing the game sees. Global value stays 0 (best for SM3DW).

| Title (scene) | fast_gpu_time 0 | 1 | 2 |
|---|---|---|---|
| SMB Wonder (Flower Kingdom opening, 200 % limit) | 47.73 / 47.85 | **50.0 / 50.15**, per-game ini 50.02 | 49.97 |
| Hades (first room, combat) | 56.48 | 56.75 | |
| Kirby (first island) | 29.43 | 25.8 | |
| Paper Mario (opening, stock driver) | 25.73 | 25.18 | |
| Link's Awakening (Mabe Village, stock + stockpin) | 49.66 | 49.75 | |

SMB Wonder's per-game config (`configs/per-game/010015100B514000.ini`) now sets `fast_gpu_time=1`; rendering
unchanged (`shots/smbw-fgt1-end.png`).

Paper Mario on stock (opening cutscene, 25.2–25.8 base): vsync FIFO-relaxed 25.5, mailbox 24.9, async presentation
off 23.35 (p50 50 ms), GPU accuracy high 24.77. None helps; GPU 46–62 % busy and no thread saturated, so the
limit is still unidentified.

## 0.75x (540p) as a possible per-game exception (2026-12-08, not applied)
The remaining GPU-bound titles at 0.75x, everything else as configured:

| Title | 1.0x (720p) | 0.75x | 0.5x |
|---|---|---|---|
| Hades (combat) | 56.5–57.2 | **59.82** (p99 16.7 ms, GPU 63 %) | 59.77 |
| SMB Wonder (per-game ini incl. `fast_gpu_time=1`) | 50.0–50.2 | **59.7** (p99 16.71 ms, GPU 74 %) | 59.8 |
| Kirby (first island, 30 fps game) | 29.4 | **29.98** (GPU 75 %) | |
| Link's Awakening (stock) | 50.2 | | 57.4 |

Paper Mario on stock is not GPU-bound (GPU 46–62 %), so resolution doesn't apply. Global resolution remains 1.0x;
the owner's constraint is 720p.

Also checked: v9 tiles are already the hardware maximum (16x16); anisotropic filtering is already off; the most
common Hades sprite shader (86 instructions, 1.5 cycles) is the game's alpha test + HSV colour math, with no
translation overhead to remove.

## Eden RP4 (modified Eden): Link's Awakening pipeline trace (2026-12-08)
Side-by-side build `dev.eden.eden_emulator.rp4` (see `eden/README.md`). Same per-game config as the official app
(stock `pin-2`, async GPU off). Mabe Village walk, `harness/run_la_bench.sh`:

| Build | fps |
|---|---|
| official Eden v0.2.1 | 50.21 / 49.84 |
| RP4, unmodified | 49.86 |
| RP4 + BCn → ETC2/EAC transcode | 49.41 (47.47 while screen-recording); visuals unchanged. Only 99 MB of LA's textures are BC (33.7 MB after transcoding); the rest is ASTC, which the G77 samples natively |
| RP4 + transcode + 3-image applet capture | 49.5 / 50.03 / 49.6 / 49.52 |
| … + capture refreshed every 8th frame | 50.28 / 49.39 |

Frame tracer (`TRACE=1`, `tools/edentrace/analyze.py`, 10 s of the walk):

- Guest frames (QueueBuffer to QueueBuffer) median 18.5 ms; the emulated vsync repeats a frame on ~1 in 5 ticks.
- In sync-GPU mode the game's `nvservices` thread blocks on Eden's `GPU` thread for every GPFIFO submit (~5.9 ms per
  frame).
- Before the fix, the `GPU` thread spent 21 % of its time in `MasterSemaphore::Wait`, all of it inside
  `RenderAppletCaptureLayer`: the applet capture `BlitScreen` had one image, so `Layer::ConfigureDraw` waited for
  the previous frame's tick (6.7 ms on 6 of 10 frames).
- With 3 images those waits only happen when the GPU is a full 3 frames behind (the waited tick is the latest one
  submitted). The capture blit no longer serializes anything, but fps doesn't move: in the heavy stretches the
  host GPU itself takes more than 16.7 ms per frame.

So LA at 720p is now GPU-throughput-bound in its slow frames. The serialization fix is kept: it applies to every game.
One run of the first capture-fix build froze after spawning; that run logged a guest access fault at address 0,
and every thread went idle with no traced span still open. It didn't recur in 6 later runs. Watching for it.

### Render passes on the tiler (Eden RP4 tracer, `tools/edentrace/renderpasses.py`)
| | LA (Mabe Village) | SMB Wonder (opening) |
|---|---|---|
| render passes per guest frame | 42 | 54 |
| passes ending on a guest barrier (before) | 27 WFI | 44 fragment barrier |
| attachment pixels loaded at pass begin, per frame | 27.2 M (~30 screens) | 23.8 M |
| clears per frame / first op of the pass and full area | 10.9 / 10.9 | 27.3 / 24.3 |
| loads a first-op full clear could skip | 10.2 M px (37 %) | 3.6 M px (15 %) |

- **Lazy WFI / lazy fragment barrier** (`debug.eden.lazy_wfi`, `debug.eden.lazy_fb`; keep the pass open, end it only
  if a later draw samples a current render target): pass count unchanged (54 / 42). The barriers sit right before
  real framebuffer switches, so they cost nothing extra. fps: SMBW 51.15, LA 49.6 (no change). Left in, off by default.
- **Clear on begin** (`debug.eden.lazy_clear`): Eden begins every render pass with `LOAD_OP_LOAD`, then clears with
  `vkCmdClearAttachments`. On a tiler the attachment is read from memory first anyway (PanVK implements the clear as a
  draw). When the clear covers the whole render area and comes before anything else in the pass, the fork patches the
  not-yet-submitted begin to a `LOAD_OP_CLEAR` variant of the render pass (load ops don't affect compatibility).
  - **lc2 build** (Eden RP4, stock driver + `stockpin`, LA async GPU off, 720p): LA **50.57 / 50.54 / 49.45**
    with it on vs **48.63 / 49.18 / 46.92 / 48.99** off (same APK, alternating runs); SMB Wonder 51.33 (was
    50.95–51.2). Recorded LA run: 0 flashes.
  - **But LA froze in 3 of 6 runs with it on, 0 of 4 off.** Each freeze is a guest null-pointer access ~105 s in
    (Eden log: a third `Unmapped InvalidateNCE for 4096 bytes @ 0x0` from the NCE fault handler; every run logs two at
    ~26 s), after which presentation stops (fps drops, GPU load ~0). Earlier, one such freeze in ~10 runs without the
    change (cap3 build).
  - Review found two ways lc2 could change what is rendered: (1) `Framebuffer::HasAspectColorBit` maps an unbound RT
    to attachment 0, so a clear aimed at an unbound RT (a no-op in `vkCmdClearAttachments`) overwrote RT 0's pending
    clear value; (2) `BlitImageHelper` draws into the current pass (`ClearColor`, `Convert*`, `BlitDepthStencil`)
    didn't mark the pass as drawn into, so a later full clear could be moved in front of them. lc3 fixes both.
  - **lc3** (both fixes): LA 49.46 / 50.72 / 50.76 / 48.95 / 50.31 / 50.79, **still 2 of 6 froze**. So neither bug was
    the cause.
  - **lc4** adds a guest-fault logger to Eden's NCE handler (PC, registers, code words around the PC, frame-pointer
    walk; first 16 faults per session). The freeze, caught on the first run (~130 s in), is a guest virtual call
    through a null member: `ldr x0,[x0,#0x10]; ldr x8,[x0]; ldr x2,[x8,#0xa0]; br x2`, with the object's field at
    +0x10 = 0. Eden skips data aborts (`pc += 4`), so the game then jumps through garbage and stalls. The two faults at
    ~26 s in every run are a separate, harmless null read (`ldrb w8,[x0,#0x38]`) at boot.
    The null member is game state, not GPU data. Clear-on-begin evidently changes what the game sees (the only
    GPU→guest paths at low GPU accuracy are query results, semaphores and buffer downloads) or its timing enough to hit
    a race. Gain is ~1.5 fps in LA (still ~50), so **clear-on-begin stays off** (`debug.eden.lazy_clear` default 0).

### Narrower post-render-pass barrier (`debug.eden.rp_barrier=1`, Eden RP4 rb1)
Eden ends every render pass with an image barrier from the fragment/attachment stages to `ALL_COMMANDS`. On a tiler
that could stop the next pass's vertex/tiling work from overlapping this pass's fragment work (~42 passes per LA
frame). rb1 can narrow the destination to the fragment, transfer and compute stages. Alternating runs:

| | on | off |
|---|---|---|
| LA (stock + `stockpin`, async off) | 48.65 / 49.74 / 49.66 | 49.11 / 49.02 / 49.03 |
| SMB Wonder (PanVK `5m`) | 50.85 | 50.88 |

No gain on either driver (within run-to-run noise), so the vertex/fragment overlap isn't what limits these frames.
Left in, off by default.

### Hades: clear-on-begin is worth +3 fps (Eden RP4 lc5, PanVK `5m`)
| Hades, first room, running and attacking | fps |
|---|---|
| Eden RP4, all options off | 56.18 / 55.96 |
| + narrow post-pass barrier (`debug.eden.rp_barrier=1`) | 56.58 / 56.53 |
| **+ clear-on-begin** (`debug.eden.lazy_clear=1`) | **59.63 / 59.14** |
| clear-on-begin through the per-game setting (`rp4_lazy_clear=true`) | 58.85 / 58.96 / 59.21; **5-min soak 59.66** (p99 16.72 ms) |

PanVK implements `vkCmdClearAttachments` as a draw over the already-loaded tile, so on PanVK the change removes
both the load and the clear draw. Screenshots match with it off and on. No guest faults, and the game is still
running normally at the end of the soak. Clear-on-begin is now a per-game setting, `rp4_lazy_clear` ([Renderer];
`debug.eden.lazy_clear=1` still forces it on everywhere), enabled for Hades only.

Clear-on-begin on the 30 fps-capped titles (Eden RP4 lc5, alternating runs): Kirby first island 29.56 / 29.54 on vs
29.71 / 29.52 off (vertex-bound, GPU 87 %); Paper Mario opening 30.01 / 30.01 on vs 30.01 / 30.01 off (at its cap).
No change, so it stays off for both.

### Per-render-pass GPU time (Eden RP4 gp1, `debug.eden.gpuprof=1`, `tools/edentrace/gpupasses.py`)
Timestamps (TOP_OF_PIPE before each `vkCmdBeginRenderPass`, BOTTOM_OF_PIPE after the post-pass barrier), read back
once the submission retires, recorded in the frame trace (`TRACE=1`). The timestamps cost fps themselves (SMBW 39,
LA 46, Hades 35 while profiling), so absolute times are inflated; the split is what matters.

| | passes / frame | summed GPU ms / frame | where it goes |
|---|---|---|---|
| SMB Wonder | 54 | 17.7 | a 1280×720 3-attachment framebuffer (2 passes, 7.1 ms) and a 1280×720 2-attachment one (5 passes, 4.5 ms); the rest is a downsample/blur chain |
| LA | 42 | 18.5 | ~12 full-screen 1-attachment passes (5.6 ms), 4 full-screen 2-attachment (5.5 ms), the 2048² shadow map (2.1 ms) |
| Hades | 83 | 16.1 | **78 passes on two 1280×720 2-attachment framebuffers (15.5 ms)**, ~0.2 ms each |

Hades' end reasons (`renderpasses.py`): 81.6 of 84 passes per frame end at the guest's WaitForIdle, between draws
to the same framebuffer. Each restart reloads and re-stores both attachments: 149 M attachment pixels loaded per frame
(~160 full screens). Eden's WFI barrier itself waits at TOP_OF_PIPE, which blocks nothing; its only real effects are
ending the pass and the post-pass barrier.

### Hades: keeping the pass open across WFI (`debug.eden.lazy_wfi=1`, Eden RP4 gp2)
gp2 also makes a deferred WFI end the pass before any later draw in it that samples one of the pass's render targets
(the lazy-fragment-barrier check), so feedback reads still see finished data. With clear-on-begin on in both arms:

| Hades, first room | fps | p99 ms | GPU load | passes / frame | attachment px loaded / frame |
|---|---|---|---|---|---|
| lazy WFI off | 58.23 / 58.82 | 33.4 | 78 % | 84 | 149 M |
| **lazy WFI on** | **59.92 / 59.83 / 59.83** | **16.7** | 51 % | 14 | 21 M |

Every frame lands on vsync. 4 passes per frame now end because a draw reads a render target. Screenshots match.
Now a per-game setting, `rp4_lazy_wfi`, on for Hades (`configs/per-game/0100535012974000.ini`).
Through the per-game settings (props off): Hades 59.77 / 59.83, 5-min soak 59.72 (p99 16.71 ms). Lazy WFI on the
30 fps-capped titles: Kirby 29.87 / 29.83 on vs 29.75 / 29.60 off; Paper Mario opening 30.01 vs 30.03 (at its cap).

### Kirby and Paper Mario render passes (gp2 profiler and tracer)
| | passes / frame | GPU ms / frame (profiled) | main end reasons |
|---|---|---|---|
| Kirby, first island | 80 | 30.4 (16.7 in a 960×540 framebuffer with 7 attachments) | 68 WFI, 9 framebuffer switch |
| Kirby + lazy WFI | 79 | — | 39 framebuffer switch, **33 a draw samples a current render target**, 2 submit |
| Paper Mario, opening | 60 | 24.6 (9.4 in 15 single-attachment 1152×648 passes) | 29 framebuffer switch, 16 fragment barrier, 13 WFI |
| Paper Mario + lazy WFI + lazy fragment barrier | 59 | — | 50 framebuffer switch, 6 render-target read |

Neither game benefits. Kirby's WFIs come right before draws that sample what was just rendered (80 distinct
framebuffers per frame), so the pass has to end anyway: 29.83 fps, GPU 87 %. Paper Mario's barriers and WFIs come
right before a framebuffer switch (59 vs 60 passes; GPU 69–71 % vs 68–72 %, fps at the 30 cap either way).
Hades was the one title with large same-framebuffer splits.

### Pokémon Brilliant Diamond on Eden RP4 (gp2, PanVK, per-game speed limit 200 %)
53 passes per frame, 39 ending at WFI, 13 clears (10 at the start of a pass, full area). Alternating runs, same walk
from the bedroom out of the house (end screenshots match in position):

| wfi / clear | fps |
|---|---|
| off / off | 52.71 / 53.28 |
| on / off | 52.91 / 54.04 |
| off / **on** | **57.56** |
| on / on | 57.17 / 57.98 |

Clear-on-begin is the gain (+4.5); lazy WFI does nothing here (its WFIs sit before framebuffer switches once the
pass merges). No guest faults. Per-game `rp4_lazy_clear=true` added to `configs/per-game/0100000011D90000.ini`
(runs through the ini: 56.94 / 59.31, though that route ended indoors).
5-min soak through the per-game ini (walk loop, then standing in the house; the route ends indoors): 59.38 fps,
p99 16.75 ms, no guest faults, game still running normally.
Profile with clear-on-begin on (gp2 profiler, inflated by the timestamps: 39 fps while profiling): 68 passes per
frame, 17.0 ms summed. 1280×720 two-attachment passes 7.1 ms (12.6 / frame), single-attachment 3.7 ms (9 / frame),
the 4096² shadow map 1.3 ms, and ~28 tiny passes (≤ 160×90, a luminance / bloom reduction chain) at ~0.08 ms each,
which is mostly fixed per-pass cost. The remaining headroom is in that fixed per-pass cost (driver side) and in the
full-screen passes' own work; no avoidable splits left.

### The LA freeze is not caused by clear-on-begin (Eden RP4 q1)
q1 records whether occlusion counting (`zpass_pixel_count_enable`) is on at each clear, and
`debug.eden.lazy_clear_noq=1` leaves clears alone while it is. Every LA clear (4.4 color + 7.1 depth per frame)
happens with counting on, so with `lazy_clear=1 noq=1` no LA clear is converted, which makes it the same as off.
LA still froze: 6 runs gave 48.81 / 49.22 / 48.58 / 47.91, then **run 5 froze** (third guest fault, 49.2 until it
stopped) and **run 6 crashed at boot**: a burst of null-page faults at ~26 s (the spot where every run logs two),
then a guest `Userspace PANIC` (svcBreak). So the freeze is a pre-existing intermittent guest fault on this build,
and the earlier "0 of 4 off" was luck. Checking the official app next.

Side results with `noq=1`: Hades keeps its gain (59.63; its clears happen with counting off), PBD loses it (52.47;
all its clears happen with counting on).
Official Eden v0.2.1, same LA config and walk, 6 runs: 49.56 / 49.13 / 49.11 / 49.75 / 49.42 / 48.92, **no freezes**
(each log has the usual two boot-time null reads, no panic). Eden RP4 runs with no clear converted have now frozen
in 3 of ~28 (cap3 build 1, q1 2), so the RP4 build makes LA's latent guest race (the null reads at boot are the same
code in both) more likely to fire. Its timing differs from the official app (the applet-capture fix, the tracer
hooks, BC transcoding). **LA stays on the official app** (its per-game config there: stock + `stockpin`, async GPU off),
where it runs at ~49.5 with 0 flashes and no freezes. Hades and PBD, the two titles using Eden RP4 settings, passed
5-minute soaks with no faults.

### Paper Mario: the castle courtyard (new `harness/run_pm_castle.sh`, Eden RP4, stock `pin-4` + Dynarmic)
Route: opening, then the dialogue and the kart drive to Peach's Castle (~95 s of A presses), then a 20 s bench
standing in the courtyard. The drive itself holds 30; arriving in the courtyard drops to 15, then the scene runs at:

| | fps | p99 ms |
|---|---|---|
| Eden RP4, options off | 18.94 | 183 |
| + clear-on-begin | 20.43 | 167 |
| + clear-on-begin, lazy WFI, lazy fragment barrier | 19.66 | 183 |
| 0.5x resolution (diagnostic only; 720p restored) | 26.82 | 133 |

Profile (gp2): ~46 ms of GPU per frame, 61 passes. Half of it, **22.9 ms, is one 1152×648 four-attachment pass
(the scene's G-buffer): 3 passes per frame averaging 7.3 ms, up to 54 ms**. Then 15 single-attachment full-res passes
(5.8 ms) and 3 × 1280×720 (4.2 ms). The trace shows the whole pipeline waiting on the GPU (present copy 50 ms per
frame, the GPU thread's capture blit waiting 38 ms on the semaphore). Quarter the pixels gives only +40 %, and the
G-buffer pass varies 7× between frames. That points at geometry-side cost in the stock driver (possibly tiler-heap
overflow with this much geometry), not something Eden does per pass. PanVK, where that could be looked into, renders
this game mostly black (12 fps). Not fixed: Paper Mario holds 30 in the opening and the drive and drops to ~19–20 in
the castle courtyard.

### `fast_gpu_time` on LA and PBD (2026-12-09)
Global setting set per run, restored to 0 afterwards in both apps.
- LA, official app: 0 → 48.22 / 48.20, 1 → 48.11, 2 → 48.23 / 48.42. No effect. (One "1" run reads 59.8 because the
  route ended on the game's "wake up" screen, so it doesn't count.)
- PBD, Eden RP4 with per-game clear-on-begin: 0 → 59.16 / 59.15, 1 → 59.35 / 59.28, 2 → 59.35 / 59.06. No effect.
  These runs' route ends in the downstairs room (indoors ~59.2; the outdoor route measured 57.2–58.0).

## PanVK project: where SMB Wonder's GPU time goes (2026-12-09)
The owner chose to work on PanVK for the remaining GPU-bound gaps (SMB Wonder ~51, PBD ~57.5 outdoors). All runs: official
Eden v0.2.1, SMB Wonder per-game config, Flower Kingdom opening (`harness/run_smbw_bench.sh`), 720p.

**Per-job cache flushes (`5p`, `debug.mesa.panvk.rp4.skipcache` bitmask).** PanVK never sets kbase's
`BASE_JD_REQ_SKIP_CACHE_START/END`, so every atom cleans and invalidates the GPU L2 at both ends (the GPU is not
IO-coherent here: kbase coherency mode "none").

| skipcache | fps | rendering |
|---|---|---|
| 0 (default) | 50.72 / 50.76 | correct |
| 63 (skip all) | 51.98 / 54.72 | **corrupt** (`shots/smbw-5p-sc63-start.png`) |
| 10 (skip end flushes on fragment + vertex atoms) | 51.28 | correct |
| 5 (skip start flushes) | 51.42 | **corrupt** |

So the flushes are worth ~0.5 fps; not the fixed cost. Knob left in, default 0. On PBD (route ends indoors) 59.31 vs 59.63.

**Eden RP4 clear-on-begin / lazy WFI on SMB Wonder**: 51.0 / 51.14 (clear) vs 51.14 (off) vs 51.15 (both): no effect.
One SMBW launch on Eden RP4 hung at a loading screen after a guest fault (`HandleFailedGuestFault`), the same latent
guest race as LA; SMBW stays on the official app.

**Kernel-job tracer (`5q`+, `debug.mesa.panvk.rp4.atrace=<delay s>`, `.atrace.secs`, `tools/atrace/analyze.py`).**
Records when each kbase atom is queued, sent and completed (a helper thread polls the kbase fd during the window),
then rebuilds each job slot's busy time and attributes idle time to the dependency chain that held it.
SMB Wonder, 3 s (`5q`, 50.0 fps):

| slot | atoms / frame@60 | ready→complete | idle, waiting for CPU submit | idle, waiting for dependencies |
|---|---|---|---|---|
| fragment (JS0) | 57 | 2337 ms of 2994 | 108 ms | **549 ms** |
| vertex/tiler (JS1) | 57 | 517 ms | | |
| compute (JS2) | 136 | 207 ms | | |

The fragment slot's dependency waits by critical chain: 399 ms `vtc ← join ← compute ← …`, 104 ms
`vtc ← frag ← vtc`. About 33 times per frame (mean 81 µs, p90 215 µs), a render pass's vertex job waits on a
dependency-only join atom that waits on a compute atom, which itself waited on the previous render pass's fragment
atom.

**What the compute atoms are (`5r`, `debug.mesa.panvk.rp4.dstack=<n>`: call stacks of dispatches that open a new
atom).** 15,000 stacks: 94 % open a new atom because a barrier waits on fragment work, and **70 % come from Eden's
`QueryCacheRuntime`**: at every guest wait-for-idle with pending occlusion queries, Eden ends the render pass and
issues `ALL_COMMANDS → TRANSFER`, `vkCmdCopyQueryPoolResults` (a compute dispatch in PanVK), the prefix-scan or fill
pass, the copies into the guest buffers, then `TRANSFER → ALL_COMMANDS`, so the next pass waits for all of it.

**Driver `5s`/`5t`: render pass depends on the compute atom directly (`debug.mesa.panvk.rp4.cmpdirect`, default on).**
When a render batch's only extra wait is the compute atom just submitted (`5t`: plus query-reset waits on
fragment atoms, which that compute atom already covers after a fragment barrier), its vertex/tiler atom depends on
the compute atom instead of on a join atom, and drops the heap-reuse dependency.

| SMB Wonder | on | off |
|---|---|---|
| `5s`, official Eden (queries synced at every WFI) | 50.61 / 50.79 | 49.94 / 49.98 |
| `5t`, Eden RP4 + `rp4_wfi_noquery` (fires on 365 of 418 compute waits) | 52.84 / 52.86 | 52.60 / 52.87 |

No failed atoms in any run. The kernel hop through the join atom is cheap; the cost is the serialization itself.

**Eden RP4: query results at fences only (`rp4_wfi_noquery`, per-game; `debug.eden.wfi_noquery=1` forces it).**
`RasterizerVulkan::WaitForIdle` no longer calls `query_cache.NotifyWFI()`. Pending occlusion results are still synced
by `CommitAsyncFlushes()` before any fence the guest can wait on signals, so values the guest CPU reads after a
fence are unchanged. A guest GPU read of a query report right after a WFI would see the older value; hence per-game.

| SMB Wonder, Eden RP4, driver `5s` | noquery on | off |
|---|---|---|
| Flower Kingdom opening | **52.79 / 52.69** | 50.85 / 50.57 |
| + lazy WFI + clear-on-begin | 53.52 / 53.15 | (lazy WFI only: 52.81 / 53.20) |
| through the per-game ini (no props) | 52.87 / 53.05 | |

No guest faults in these runs; rendering unchanged (`shots/smbw-nq1-start.png`). Now in
`configs/per-game/010015100B514000.ini`. Lazy WFI / clear-on-begin add nothing measurable on top.

After that, 53 % of the remaining dispatches that open their own atom are `QueryCacheRuntime::SyncValues` (the GPU
copy of query results into guest buffers, at fence time), then buffer-cache copies, the game's compute, image copies.
Upstream Eden already skips that sync on the stock Arm driver and Turnip. Doing the same on PanVK
(`rp4_skip_query_sync`, Eden RP4 nq3): 52.66 / 53.00 on vs 52.77 / 52.83 off, no gain, so it stays off.

`rp4_wfi_noquery` on the other titles (Eden RP4 nq3, alternating runs):

| Title | on | off | |
|---|---|---|---|
| Link's Awakening (stock `pin-2`, Mabe Village) | 49.15 / 49.58 | 48.58 / 49.41 | no real gain; LA stays on the official app |
| Pokémon BD (PanVK, route ends indoors) | 59.48 / 59.41, p99 16.7 ms | 59.26 / 59.28, p99 33.4 ms | every frame on vsync; added to `configs/per-game/0100000011D90000.ini` |

SMB Wonder 5-minute soak on Eden RP4 with the global driver back on `5m` and the per-game ini: **53.02 fps**, no
guest faults, no failed atoms. SMB Wonder now runs from the Eden RP4 app.

SMB Wonder shader stats (`results/counters/smbw-5m-shaderdb.txt`): 512 fragment shaders. By their static bound:
271 varying, 148 FMA, 69 load/store. The heaviest (37 cycles, 61 registers, 13 spills) are load/store-bound. Spill reserve
0 vs the default 4 (shader caches off, Eden RP4): 52.35 / 52.79 vs 52.86 / 52.77, no change. The remaining gap is
shader throughput: varying interpolation, UBO loads past the push budget, and spills in the G-buffer shaders.

## PanVK project round 2: PBD outdoors, merged upload copies (2026-12-09)
**PBD outdoor bench** (`harness/run_pbd_outdoor.sh`): Continue from the save at the living-room door, walk out
into Twinleaf Town, loop on the path south of the house while benching. Eden RP4 with the PBD per-game ini
(clear-on-begin, `rp4_wfi_noquery`). 6 × 60 s: **57.6 avg** (56.8–58.2). GPU 85–87 %.

Atom trace (driver `5t`, 3 s window): the fragment slot is busy 2561 ms, waits 352 ms on dependencies and 81 ms
on CPU submits. Dependency waits by chain: vertex ← join ← compute (2.5 per frame, mean 360 µs), vertex ← compute
← compute (5.2 per frame, 111 µs). Dispatch stacks of the compute jobs that open their own kernel atom
(`debug.mesa.panvk.rp4.dstack`, 10 000 samples, Eden RP4 unstripped lib, `tools/prof/symbolize.py` + inline
frames): `BufferCacheRuntime::CopyBuffer` with barriers 30 %, the game's own `DispatchCompute` 26 %,
`TextureCacheRuntime::CopyImage` 18 %, `QueryCacheRuntime::SyncValues` at fences 12 %, upload-buffer copies 10 %,
`CopyBufferToImage` 5 %. 90 % open a new atom because of a barrier on fragment work (Eden's ALL_COMMANDS →
TRANSFER before each copy).

**`5u`: merge a copy into the previous compute batch when that batch already waited for all fragment work**
(it is the last batch recorded, so no fragment work came in between; the cache-flush job + job barrier covers the
compute → compute part). `PANVK_RP4_CMP_MERGE_FW`, default on in `5u`. Compute atoms 91.9 → 80.1 per frame,
fragment dependency waits 352 → 300 ms per 3 s. fps, alternating 60 s runs: `5t` 57.79 / 58.15 / 56.76,
`5u` 57.62 / 57.50 / 58.15. No change, so `5u` isn't adopted (global driver stays `5m`).

**`rp4_skip_query_sync` on PBD outdoors** (Eden RP4, `debug.eden.skip_query_sync`, 45 s runs): on 57.40 / 57.60,
off 57.49 / 57.39. No change.

**Link's Awakening on today's PanVK** (official app, per-game ini switched to `5m` for the test, restored):
39.22 / 39.78 (p50 33.3 ms, GPU 74–79 %) vs stock `pin-2` 48.48. LA stays on stock.

**`5v`: fp16 interpolation of fragment varyings** (`PANVK_RP4_MPVARY`, `debug.mesa.panvk.rp4.mpvary`, off by
default). Marks fragment-shader float inputs `medium_precision` before `pan_nir_lower_mediump_io`, so `LD_VAR` uses a
16-bit register format (Mesa's Valhall cost model charges half the varying cycles). The in-memory format still comes
from the vertex shader (`emit_varying_attrs` uses the VS bit sizes), so the layout can't mismatch. Mode 1 only takes
locations whose values never reach a texture source, a memory address or anything but ALU/phi/derivatives/colour
outputs. Mode 2 takes all of them, as a ceiling. SMB Wonder, Eden RP4, shader caches off in every arm:

| mpvary | fp16 locations | fps | GPU |
|---|---|---|---|
| 0 | — | 53.00 | 79.8 % |
| 1 | 1525 in 449 fragment shaders | 53.15 | 80.6 % |
| 2 | 3146 in 513 | 53.13 | 80.4 % |

No gain even at the ceiling, so the static "varying-bound" label doesn't describe what limits SMBW's frames. Stays off.

**SMB Wonder on the stock driver with today's Eden RP4 settings** (per-game ini: noquery, speed limit 200 %):
stock `pin-4` 48.23 / 48.35 (p99 50 ms, GPU 68 %) vs PanVK `5m` 52.98. PanVK stays.

## Eden RP4 np1: no barrier after the query-result copies (`rp4_query_nopost`) — SMB Wonder 53 → 55.4 (2026-12-09)
SMB Wonder's atom trace (Eden RP4 + noquery): fragment slot busy 2340 of 2991 ms, **553 ms waiting on dependencies**,
mostly vertex ← join ← compute (26 per frame, mean 100 µs). At 80 % GPU load and ~15 ms of GPU work per frame, that idle
time is the gap to 60. The largest group of compute jobs that open their own atom is
`QueryCacheRuntime::SyncValues` (query results copied into guest buffers at each fence). `QueryCacheBase::NotifyWFI`
brackets them with ALL_COMMANDS → TRANSFER (the copy waits for all fragment work, fine: it runs on job slot 2) and
TRANSFER → ALL_COMMANDS, which makes the next render pass's vertex/tiler job wait for the copy. So every sync point
became frag(N) → copy → vertex(N+1) → frag(N+1), with the fragment slot idle in between.

np1 can drop the second barrier (`debug.eden.query_nopost=1`, per-game `rp4_query_nopost`). Uploads and downloads
of those buffers keep their own pre-barriers, so CPU reads and later copies still see the results; only a GPU command
reading the results right after the copy could see the previous value.

| SMB Wonder, Eden RP4 np1, PanVK `5m` | fps | GPU |
|---|---|---|
| nopost on (alternating runs) | **55.13 / 55.24** | 84 % |
| nopost off | 52.74 / 52.90 | 81 % |
| per-game ini, 5-min soak | **55.42** (p50 16.68, p99 33.4) | 84 % |

End screenshots match (`shots/smbw-np1-end.png` vs `smbw-np0-end.png`). No failed atoms, no guest faults. On for SMB
Wonder (`configs/per-game/010015100B514000.ini`).

**np2: no barrier before the copies either** (`rp4_query_nopre`, payload values only / `query_nopre_all`, always;
SMB Wonder with per-game nopost): CPU values only 55.02 / 54.93, always 54.82 / 54.89, off 54.93 / 55.11. No gain:
the copies wait on job slot 2 and no longer hold up graphics. Off.
PBD outdoors with nopost (`debug.eden.query_nopost=1`, 45 s): 57.96 / 56.76 vs 57.56 / 57.56 off. No change; SMBW only.
On top of nopost (SMB Wonder, np2): narrow post-pass barrier (`debug.eden.rp_barrier=1`) 55.05 / 55.02, clear-on-begin
(`debug.eden.lazy_clear=1`) 55.37 / 55.19, neither 55.50 / 54.74. No change.

**Link's Awakening with nopost** (Eden RP4 np2, LA per-game stock `pin-2`, async off; `debug.eden.query_nopost`):
49.40 / 49.59 on vs 49.61 / 49.64 off; GPU load 64 % vs 70 %. Less GPU work, same fps: LA isn't GPU-bound. The
"indirect-draw macro fallback" in the earlier GPU-thread profile is Eden's normal path for inline draw parameters
(`RefreshParameters` is a no-op below GPU accuracy High), not an extra sync. Nothing to remove there.

## Paper Mario on PanVK: blend shaders (2026-12-09)
`5w` logs why PanVK picks a blend shader (`debug.mesa.panvk.rp4.blendlog=1`, once per distinct case). Paper Mario's
opening on PanVK (Eden RP4, per-game driver switched to `5w` for the run, restored after; 13.3 fps, scene black
except the sky and dialogue box) uses four, all because the G77's fixed-function blender can't do the equation:

| RT format | colour equation | alpha equation |
|---|---|---|
| R11G11B10_FLOAT | MAX(src, dst) | ADD(src·1, dst·0) |
| R8G8B8A8_UNORM | MAX(src, dst) | ADD(src·1, dst·0) |
| R11G11B10_FLOAT | ADD(src·0, dst·src) (multiply) | ADD(src·1, dst·0) |
| R16G16B16A16_FLOAT | ADD(src·0, dst·src) (multiply) | ADD(src·0, dst·src_alpha) |

Mali fixed-function blending has no MIN/MAX, and for float targets only accepts ZERO/ONE/SRC_ALPHA/INV_SRC_ALPHA
factors (plus ZERO + INV_SRC_COLOR / DST_ALPHA). The stock driver shows 0 blend-shader calls in this game (it folds
blending into the fragment shader). Next: check whether these blend shaders are what blacks out the lit scene.
`5x` diagnostic (`debug.mesa.panvk.rp4.blend.hack`: 1 = MIN/MAX → ADD, 2 = blending off wherever a blend shader
would be needed): with both, no blend shaders run, yet the scene is just as black and the rate the same (13.33 / 13.36
fps, GPU 93–96 %). So blend shaders are neither the black screen nor the slowness. Paper Mario stays on the stock
driver; the PanVK path for it would be a separate rendering-correctness project.

Fan: `fan_mode` was 4 (set to 5 again, the earlier High Performance setting). PBD outdoors 57.89 with 5, same as 4.
During runs the SoC reads 83–92 °C and Android flags skin temperature (~54–57 °C) as status 3, but fps doesn't move
with the fan setting. Dispatch-stack grouping by Eden call site is now `tools/prof/dstack_inline.py`.

**SMB Wonder frame pipeline after nopost** (Eden RP4 frame tracer, 10 s): frames are 16.7 ms with one doubled every
~13 (8 % of frames, uniform over a 5-minute soak), so the pipeline produces a frame every ~18 ms on average. The GPU
thread spends 61 % of its time in `SemWait` inside the applet-capture layer's per-slot wait, i.e. the GPU is 3
frames behind it: backpressure, not serialization. Turning the capture off (`debug.eden.capture_every=100000`)
makes it worse: 53.90 / 54.08 (p99 50 ms) vs 55.13 / 55.01. That wait acts as a frame-pacing limit.
Eden RP4 np3 makes the capture slot count a prop (`debug.eden.capture_images`, default 3). SMB Wonder: 2 slots
55.10 / 54.97, 3 slots 55.14 / 55.05, 4 slots 53.65 (p99 50 ms). Letting the GPU thread run further ahead hurts; 2 vs 3
makes no difference. Default stays 3. SMB Wonder holds at ~55.
`5u` (merged copies) on SMB Wonder with nopost: 55.25 / 55.10 vs `5m` 55.06 / 55.16. No change; global stays `5m`.

**Which Eden calls hold up the fragment slot** (PanVK `5y` atom attribution, `tools/atrace/stacks.py`; SMB Wonder,
Eden RP4 np3 + per-game noquery/nopost, 3 s, 55.6 fps). Fragment-slot dependency waits, blamed on the first compute
atom on the critical chain (or the vertex/fragment atom when there is none):

| ms / 3 s | count | blamed atom | Eden call site |
|---|---|---|---|
| 113.3 | 138 | compute | `RasterizerVulkan::DispatchCompute` (the game's compute) |
| 90.7 | 490 | vertex | `Scheduler::RequestRenderpass` (previous pass) |
| 70.8 | 1538 | compute | `RasterizerVulkan::WaitForIdle` → `vkCmdWaitEvents` |
| 63.4 + 34.7 | 384 | compute | `BufferCacheRuntime::CopyBuffer` (upload buffer / with barriers) |
| 62.3 | 147 | fragment | `Scheduler::RequestRenderpass` (render-to-texture) |
| 24.7 | 311 | compute | `QueryCacheRuntime::SyncValues` |
| 15.0 | 303 | compute | `TextureCacheRuntime::CopyImage` |

Eden's WFI records `vkCmdSetEvent` + `vkCmdWaitEvents(dst = TOP_OF_PIPE)` with no memory barriers, which orders
nothing in Vulkan, but PanVK turns the event pair into an atom that the next render pass waits for (~9 per frame).

## Eden RP4 np4: no event pair at guest WFI (`rp4_wfi_noevent`) — SMB Wonder 55 → 59.9 (2026-12-09)
`RasterizerVulkan::WaitForIdle` ends the render pass, then records `vkCmdSetEvent(flags)` +
`vkCmdWaitEvents(src = flags, dst = TOP_OF_PIPE)` with no memory barriers. A wait whose only destination stage is
TOP_OF_PIPE orders nothing, so dropping the pair keeps Vulkan semantics. On PanVK the pair became an event batch
(a compute-slot atom), and the next render pass's vertex job waited for it: 1538 such waits in 3 s of SMB Wonder.
np4 can skip it (`debug.eden.wfi_noevent=1`, per-game `rp4_wfi_noevent`); the pass still ends as before.

| SMB Wonder, Eden RP4 np4, PanVK `5m`, per-game noquery + nopost | fps | p99 ms | GPU |
|---|---|---|---|
| noevent on (alternating) | **59.92 / 59.89** | 16.71 | 85–86 % |
| noevent off | 54.91 / 55.12 | 33.37 | 83–84 % |
| per-game ini, **5-min soak** | **59.92** | **16.70** | 86 % |

No failed atoms, no guest faults; screenshots correct (`shots/smbw-ne1-end.png`, `smbw-ne-soak-end.png`).
On for SMB Wonder (`configs/per-game/010015100B514000.ini`). Found with the `5y` atom attribution above.

### PBD outdoors with `rp4_wfi_noevent` (2026-12-09)
| Pokémon BD, Twinleaf outdoors walking (`run_pbd_outdoor.sh`), Eden RP4 np4, PanVK `5m` | fps |
|---|---|
| prop `debug.eden.wfi_noevent=1` (alternating) | **59.20 / 59.48** |
| prop off | 57.82 / 56.98 |
| per-game ini noevent + `query_nopost` prop | 59.11 / 59.40 |
| per-game ini noevent, nopost off | 59.32 / 59.59 |
| per-game ini, **5-min soak** | **59.68** (p99 16.70 ms, 1 % low 59.86, GPU 88 %) |

nopost adds nothing on top. No guest faults; end screenshot correct (`shots/pbd-ne-soak-end.png`).
On for PBD (`configs/per-game/0100000011D90000.ini`).

### Link's Awakening with `rp4_wfi_noevent` (2026-12-09)
Eden RP4 np4, stock + `Stock-Mali-bigcore-pin-2`, async GPU off (same per-game settings as the official app), Mabe Village walk (`run_la_bench.sh`).

| LA, Eden RP4 | fps | GPU |
|---|---|---|
| prop `debug.eden.wfi_noevent=1` (alternating) | **51.00 / 51.65** | 73–74 % |
| prop off | 48.75 / 49.01 | 66–71 % |
| noevent only (sweep, rounds 1/2) | 51.08 / 51.48 | 71 % |
| + `wfi_noquery` | 51.04 | 69 % |
| + `wfi_noquery` + `lazy_wfi` | 50.67 | 71 % |
| + `wfi_noquery` + `lazy_wfi` + `lazy_clear` | 52.34, 48.74 (screen-recorded), 50.71 / 51.62 / 51.12; one run froze (black, FPS 0) | 53–74 % |

The sweep's prop resets failed (zsh does not word-split `$props`), so the options accumulated: the rows above give what was
actually set. No combination beats noevent alone; the full stack froze once. Recording with noevent + all three: 0 flashes in 587 frames.

LA 5-min soak with per-game noevent (Eden RP4): **50.39** (p99 50 ms, GPU 73 %), 0 flashes in 1218 recorded frames, end
screenshot correct; the usual boot-time null read logged once. **Decision: LA stays on the official app** (49.1–50.2, no
freezes in any run). The RP4 build still freezes LA intermittently (once more in today's sweep, ~3 in 28 before), and
+1–1.5 fps does not justify that. `configs/per-game-rp4/01006BB00C6F0000.ini` keeps the RP4-app config for testing.

### Paper Mario castle courtyard with `rp4_wfi_noevent` (2026-12-09)
Eden RP4 np4, stock `pin-4` + Dynarmic, `run_pm_castle.sh` (30 s): noevent **23.31 / 21.70** vs 21.35 / 20.90 off
(p99 150–167 ms, GPU 76–79 %). Small but in both pairs; on in PM's RP4-app config (`configs/per-game-rp4/0100A3900C3E2000.ini`).
Still GPU-bound well under the 30 cap there.

### Kirby and the Forgotten Land with `rp4_wfi_noevent` (2026-12-09)
Eden RP4 np4, PanVK `5m` (global), `run_kirby_bench.sh` (first island, running, 20 s): noevent **30.00 / 29.94** vs
29.70 / 29.62 off (p50 33.36 ms, GPU 85–88 %). Small but in both pairs; render correct (`shots/kirby-ne1.png`).
On in Kirby's RP4-app config (`configs/per-game-rp4/01004D300C5AE000.ini`, just the one setting).

### LA on PanVK `5m` with `rp4_wfi_noevent` (2026-12-09)
Eden RP4 np4, LA's RP4 config with the driver switched to `5m` (async GPU off): noevent **43.62 / 46.47** (before the fix: 39.5);
+ `wfi_noquery` + `query_nopost` 42.50 / 42.33. Recording: 0 flashes in 1083 frames. Still below stock (51), so LA stays on stock.

### LA: what still limits it after `rp4_wfi_noevent` (2026-12-09)
- 0.5x (diagnostic only, Eden RP4 + noevent, stock `pin-2`): **57.59 / 58.05**, GPU 50–51 %. Even with half the
  GPU idle it misses vsync now and then, so LA is not GPU-throughput-bound.
- Per-thread CPU during the 720p walk (`/proc/<pid>/task/*/stat`, 10 s, 49.6 fps, GPU 63 %): `GPU` 32.5 %,
  `CPUCore_0` 27.4 %, `mali-cmar-backend` 23.4 %, `VulkanWorker` 15.9 %, `CPUCore_1/2` ~10 %. Nothing is saturated.
  This matches the 12-08 shim sampler: a serial chain (guest → GPU thread → driver submit → GPU) where about 1 frame in 5 runs
  past 16.7 ms.
- The "indirect-draw macro fallback" seen in the 12-08 profile is not a sync point. With GPU accuracy Normal,
  `RefreshParametersImpl` returns at once, and the fallback is just the direct draw with inline parameters.
- The RP4 build is v0.2.1 + `eden/rp4-tuning.diff` (35 files) on the same base commit as the official app, so the
  intermittent LA freeze is the existing guest race, triggered more often by the RP4 build's timing.

LA stays on the official app at ~50 (0 flashes). Getting it to 60 needs Eden to overlap that chain
(deeper GPU-thread pipelining in sync mode), not driver or settings work.

### LA on PanVK: `5u` is worth +4–5 fps (2026-12-09)
Eden RP4 np4 + `debug.eden.wfi_noevent=1`, LA's RP4 config with the driver switched per run (stock `pin-2` restored after):

| LA, Mabe Village walk | r1 | r2 | GPU |
|---|---|---|---|
| `5m` | 44.81 | 46.55 | 69–83 % |
| `5u` (merged compute copies after a fragment wait) | **50.29** | **49.97** | 91 % |
| `5v` (= `5u` + fp16 varyings) | 50.20 | 50.25 | 91 % |
| `5y` (= `5v` + diagnostics) | 49.94 | 50.15 | 91 % |

With no-event, PanVK `5u`+ now matches stock (50–51) on LA and is GPU-bound (91 %). On SMB Wonder `5u` made no
difference, so it was never made the global driver. The atom trace (`5y`, `tools/atrace/stacks.py`, 3 s) still
blames fragment-slot idle time on (a) each pass waiting for its own vertex/tiler job, which was itself held behind
earlier work (294 ms), and (b) `BufferCacheRuntime::CopyBuffer` in-order uploads (223 ms) and query copies (35 ms).

**In-order upload barrier.** When an upload's destination is already in use this frame, Eden records
`ALL_COMMANDS → TRANSFER` before the copy and `TRANSFER → ALL_COMMANDS` after it. On PanVK both make the next pass's
vertex job wait for the previous pass's fragment job (the driver counts a TRANSFER source as possible fragment work,
since `vk_meta` may draw). Two changes, both off by default:
- Eden RP4 np5 `rp4_copy_vtxonly` (prop `debug.eden.copy_vtxonly`): each buffer gets a second usage tracker for uses
  other than pre-rasterization reads (vertex buffers and vertex/tess/geometry-stage UBOs are tracked only in the
  first). If an in-order upload's destination was only read by those stages this frame, the pre-copy barrier's
  first scope is the pre-rasterization stages, not ALL_COMMANDS. The copy marks the second tracker, so a later copy
  to the same range still waits for it.
- PanVK `5z` (`debug.mesa.panvk.rp4.xfer.nofrag=1`): a barrier whose first scope is transfer-only doesn't force a
  fragment wait unless a transfer drew (`meta_gfx_start`) since the last fragment wait, or the command buffer just
  began.

**Result (np5 + `5z`, LA, no-event on, 2 rounds):** base 49.77 / 50.03; `copy_vtxonly` 50.05 / 50.01; `xfer.nofrag`
49.81 / 50.12; both 48.28 (screen-recorded, 0 flashes in 1209 frames) / 50.00. No change. LA on PanVK is now
GPU-throughput-bound (90–92 % busy), so removing dependency waits no longer helps. Both stay off by default.

### LA on PanVK: clear-on-begin +3 fps, lazy WFI −10 (2026-12-09)
PanVK `5z` (flags off), Eden RP4 np5, no-event on, 2 rounds:

| LA, Mabe Village | r1 | r2 | GPU |
|---|---|---|---|
| base | 49.53 | 49.95 | 90–91 % |
| + clear-on-begin (`lazy_clear`) | **53.38** | **52.50** | 88.5 % |
| + lazy WFI | 40.78 | 39.60 | 75 % |
| + both | 41.14 (recorded, 0 flashes / 1059 frames) | 41.13 | 72–73 % |

PanVK + no-event + clear-on-begin (~53) is the first LA setup clearly above stock (~50). Lazy WFI keeps passes open
across WFI, which on LA costs far more than it saves.

Render passes with no-event + clear-on-begin (`renderpasses.py`, 534 frames at 53.5 fps): 46.7 passes per frame, **28.05 end at
`WaitForIdle`**, 13 at a framebuffer switch; 29.5 M attachment px per frame are covered by pass begins (20 full-screen passes).
Clears: 11.6 per frame, all first-in-pass and full-area. Why lazy WFI hurt: when it ends a deferred pass, the scheduler recorded
the WFI's SetEvent/WaitEvents pair **regardless of `rp4_wfi_noevent`**, so it put back the PanVK event wait that
no-event removes. Fixed in Eden RP4 np6 (`Scheduler::EndRenderPass` checks the same setting/prop).

**np6 on LA** (PanVK `5z`, no-event on, 3 rounds): clear-on-begin 53.02 / 53.33 / 53.51; clear-on-begin + lazy WFI 51.05
(screen-recorded, 0 flashes in 1282 frames) / 53.37 / *froze at boot* (the 58.11 bench reading is of a black screen). With the fix, lazy WFI no
longer costs 10 fps, but it gains nothing on LA either. The boot freeze is the known guest race: null-page reads ~30 s
in, then a guest `Userspace PANIC` (svcBreak), with no GPU fault logged.

**LA standing:** best measured is **~53** (Eden RP4 np6 + PanVK `5u`+ + no-event + clear-on-begin, GPU 90 %), vs **~50** on the
official app (stock `pin-2`, no freezes). The RP4 build hits LA's intermittent guest race (~1 in 10 launches, at boot or
~105 s in), so LA stays on the official app for now.

## Paper Mario on PanVK: the black scene is AFBC (2026-12-09)
Opening (`run_pm_bench.sh`), Eden RP4 np6, PanVK `5z`, per-game Dynarmic; `debug.mesa.panvk.debug` flags, one per run:

| flags | fps | GPU | scene |
|---|---|---|---|
| none | 13.31 | 91 % | black (sky and dialogue only) |
| `no_bc_emul` | 13.18 | 97 % | black |
| `sync` | 12.77 | 91 % | black |
| `no_crc` | 13.32 | 94 % | black |
| `noafbc,linear` | 12.43 | 91 % | **correct** |
| `noafbc` | 12.84 | 95 % | **correct** |
| `linear` (implies no AFBC) | 12.58 | 96 % | **correct** |

So an AFBC-compressed image is where it goes wrong. The prime suspect is the rp4 `PANVK_AFBC_STORAGE` hack (default on since
the `afbcexp` builds): it keeps AFBC on v9+ colour attachments that also declare STORAGE usage, because Eden adds STORAGE to nearly every render
target. If a game really writes such an image from a shader, the G77 can't store to AFBC. Separately, PM on PanVK is slow
(12–13 fps at 91–97 % GPU vs 30 on stock).
**Confirmed:** AFBC on, only the hack off (`debug.mesa.panvk.afbc.storage=0`): 13.09 fps, scene correct
(`shots/pm-afbcst0.png`). The `PANVK_AFBC_STORAGE` hack is the cause. It was only ever worth +0.3–0.5 fps in SM3DW/BF
(frames at the vsync edge), and it breaks any game that really writes such an image from a shader.
**PanVK `6a`** = `5z` with the hack **off by default** (`=1` turns it back on). Not yet the
global driver (global stays `5m` until a regression pass).

### Paper Mario on PanVK: slow buffer copies (2026-12-09)
Atom trace of the opening on `6a` (`results/atrace/pm-6a`, 3 s, 13 fps): the compute slot is busy 79 % (per-atom p90
**58 ms**), fragment only 27 %. `stacks.py`: 1990 ms of fragment-slot waits are blamed on 69 in-order
`BufferCacheRuntime::CopyBuffer` copies (~29 ms each); query copies 53 ms, image copies 15 ms.
`6b` = `6a` + `PANVK_RP4_COPYLOG=<min bytes>` (`debug.mesa.panvk.rp4.copylog`): ~1000 buffer copies / ~420 MB every 2 s
(~16 MB per frame); the big ones are 1.4–4 MB (one 16 MB), all 16-byte aligned. A 4 MB copy taking ~29 ms is ~140 MB/s,
so it's the memory the copy reads/writes, not the copy shader's alignment path.
Memory-type flags (`debug.mesa.panvk.debug`): `cached_before_coherent` 13.08, `no_wb_mmap` 13.12. No change. Eden doesn't
import host memory (no `VK_EXT_external_memory_host` use), so kbase user-buffer pinning is ruled out too. Next: re-trace with
`5u` compute merging off, since a merged compute atom is blamed on the call that opened it and could hide heavier
dispatches behind the copy.

### Paper Mario on PanVK: the castle bottleneck is one lighting compute shader (2026-12-09)
Atom trace with `5u` compute merging off (`results/atrace/pm-6a-nomerge`, castle courtyard, 13 fps) and the new
`RP4_BUSY=1 tools/atrace/stacks.py` mode (GPU busy time per slot, by the Eden call that opened the atom):

| ms / 3 s | atoms | slot | Eden call site |
|---|---|---|---|
| 2753 | 2330 | fragment | `Scheduler::RequestRenderpass` (all render passes) |
| **2282** | **39** | compute | `RasterizerVulkan::DispatchCompute` (the game's compute) |
| 188 | 2329 | vertex | `Scheduler::RequestRenderpass` |
| 54 + 26 | 214 | compute | `BufferCacheRuntime::CopyBuffer` |

So one game dispatch per frame runs ~58 ms. Dispatch log (`rp4.displog`) and shaderdb dump (`results/counters/pm-6b-sdb.txt`,
not committed, 31 MB): it's binary 10880, a Forward+-style tiled lighting shader: 16x16 workgroups, 2952 groups per
dispatch, 11.5 KB shared memory, 12 textures, 2 storage images, 6 SSBOs. Phase 1 culls lights into a per-tile list with
shared-memory atomics; phase 2 loops over the tile's lights (each iteration: ~180 instructions, six 16-byte SSBO loads
of a 96-byte light record, no spills). Compiled at 63 registers (half occupancy), 30:34 spills:fills, all outside the
light loop. WLS sizing is 4 instances per core, as intended.
**A/B at the castle, PanVK `6b`, skipping only that binary (`debug.mesa.panvk.rp4.skip.bin=10880`): 24.31 fps, GPU 44 %
vs 10.52 fps, GPU 94.5 % without the skip.** (On the title screen the same skip changed nothing; the castle is where it
dominates.) So PM on PanVK is now mainly "make this shader as fast as on stock".

## Breath of the Wild (new, 2026-12-09)
Owner's files from `~/Downloads` (7z, stored): base v0 (14.5 GB, copied in 1 GiB chunks straight from the archive,
md5 equal on laptop and device), update v1.6.0, DLC 1. Bench `harness/run_botw_bench.sh` (no save: boot, 12 A presses
through the Shrine of Resurrection wake-up, 20 s walking; `THR=` per-thread CPU, `TRACE=1` Eden frame trace). 30 fps game.

| config | fps | p50 ms | GPU |
|---|---|---|---|
| official app, PanVK `5m` (global) | 17.05 | 66.7 | 60 % |
| official app, PanVK `6a` | 16.32 | 66.7 | 63 % |
| official app, stock pin-2 | 12.73 | 83.4 | 56 % |
| `5m` at 0.5x (diagnostic) | 18.68 | 50.0 | 55 % |
| Eden RP4 np6, `6a` / + noevent / + noevent + lazy_clear | 14.99 / 15.67 / 15.81 | 66.7 | 62–65 % |
| RP4 + `copy_vtxonly` / `xfer.nofrag` / both | 15.65 / 15.63 / 15.60 | 66.7 | |
| **Eden RP4 np7, `debug.eden.ubo_skip=65536`** | **20.04 / 20.00 / 20.04** | 50.0 | 73 % |
| np7, `ubo_skip=4096` (the stock size) / off | 15.59 / 15.61 | 66.7 | |

(The stock pin-4 run never got in game: BotW didn't boot and the harness's A presses started ANIMAL WELL from the list.)
The shrine looks dark and hazy on every driver, stock included.

**Why 15 fps:** the Eden frame trace has the GPU thread waiting ~33 ms per frame for the host GPU (`AppletCapture`
`SemWait`), yet the GPU is 60 % busy. PanVK atom trace (`results/atrace/botw-6a`): ~400 render passes per guest frame, and
fragment work waits 627 ms / 3 s behind ~10 300 in-order `BufferCacheRuntime::CopyBuffer` uploads (barriered: each
waits for the previous pass and the next pass waits for it, the chain `vtc<-cmp<-frag` 83 times per 60-Hz frame).
np7's `debug.eden.uplog=1` counts them: ~3 900/s in-order synced-memory uploads of ~4 KB (pages the CPU wrote), 0 inline.
Eden only streams uniform buffers up to 4 KB, and only while the uniform cache hit rate is below 98 %. Everything else
goes through the cached path, which re-uploads the dirty page in order. **np7 `debug.eden.ubo_skip=<bytes>`** always
streams uniform buffers up to that size; at 64 KB (the Maxwell maximum) in-order uploads drop 7 800 → 1 300 per 2 s and the
GPU-side chain mostly goes away (`results/atrace/botw-np7-ubo64k`).
**Now (20 fps, 50 ms):** CPU-bound on the 4 big cores: CPUCore_2 75 %, GPU thread 73 %, CPUCore_0 70 %, VulkanWorker 68 %,
CPUCore_1 54 % (+ audio/fencing/timing ~30 %). PanVK in-process profile of VulkanWorker: `prepare_push_uniforms` 53 %
inclusive, ~30 % of it `memcpy` reading streamed UBO contents for the rp4 UBO push from write-combined memory (each draw's
UBO now sits at a new stream-buffer address, so the per-thread copy cache never hits). GPU thread: `DmaPusher`/macro
HLE fallback (`HLE_DrawIndexedIndirect::Fallback` 38 %), `GraphicsPipeline::Configure` 44 %.
**np8: per-game `rp4_ubo_stream`** (= `ubo_skip` 64 KiB): BotW per-game ini 19.99 on `6a`, **20.08 on `5m`** (kept,
`configs/per-game-rp4/01007EF00011E000.ini`). Same switch elsewhere (prop, Eden RP4, per-game-rp4 inis on stock): LA 51.48 vs
49.51 without (within LA's run-to-run spread), PM castle 21.11 vs 24.66 (worse). So it stays BotW-only.
**BotW is guest-CPU-bound:** it's a 32-bit (AArch32) game, so Eden runs it on Dynarmic, not NCE: the profiled guest cores
spend 69–78 % in JIT code. Per 50 ms frame the busiest guest core is busy ~38 ms and the GPU thread ~35 ms, so 30 fps
(33 ms) needs both to shrink. `cpu_accuracy=Unsafe` (adds reduced-error FP and ignore-global-monitor over Auto): 20.08, no
change. Big cores held 2.6 GHz during the run (no throttling).

### Paper Mario castle on stock and LA shader capture (2026-12-09 evening)
PM castle, Eden RP4 np8, per-game stock pin-4: frame trace (`results/trace/pm-np8-stock-tr`, 25.0 fps): present thread blocked
~35 ms per frame in `vkQueuePresent`, GPU thread ~18 ms per frame waiting on the host GPU (`AppletCapture`), GPUFencingThread
waiting 93 % of the time. **At 0.5x (diagnostic only): 29.3 fps vs 24.66 at 1x**, so the castle is GPU (pixel) bound on stock
too; 720p restored. On PanVK, skipping only the lighting compute shader gave 24.3, so PanVK minus that shader ≈ stock.
LA shader capture (`harness/la_sdb.sh`, PanVK `6a`, `SDB=shaders,shaderdb`, Mabe Village, not committed: 53 MB): 99 unique
fragment shaders; the heavy ones are ~1000–1275 instructions, 25–48 static cycles, **all load/store-bound (cycles == ls)**,
one loop, 0 spills, **39–52 registers → half occupancy** (39 of 99 shaders at half occupancy). The heaviest: 48 `LD_PKA`
(dynamically indexed UBO loads), 15 texture ops, ~690 FMA. Handed (with the PM lighting shader) to an offline compiler
deep-dive (Gemini 4 Neon, xhigh): why LS-bound, can they fit 32 registers, what to change in the Bifrost/Valhall compiler.

### PanVK `6c`–`6e`: LA's light-loop shaders (2026-12-09 late)
LA's heaviest fragment shaders loop over lights. Each light is a 0x90-byte struct in a UBO, read with a dynamic offset
(`light × 0x90 + k`). The shaderdb capture (`harness/la_sdb.sh`, 192 fragment shaders, Mabe Village) showed them load/store-bound
(LS cycles = total cycles, 35 per shader, 39–52 registers, so half occupancy).

| Build | Change | What the capture shows | LA fps (Eden RP4 np8, noevent + lazy_clear, 3 alternating rounds) |
|---|---|---|---|
| `6c` | `nir_opt_licm` after GCM (scalar ALU, constants and `load_ubo` that dominate the loop exit; GCM skips loops of 100+ instructions) | Hoist happens (the loop-invariant UBO load moves out), Σ LS unchanged | 52.14 / 51.78 / 51.65 vs `6a` 51.43 / 51.85 / 51.79: no change. PM castle 10.40 vs 10.52 |
| `6d` | UBO dropped from the vectorizer's `robust_modes` | Byte-identical shaders: robustness wasn't what stopped the merge | not run |
| `6e` | Second UBO-only `nir_opt_load_store_vectorize` after the late optimize loop (+ copy-prop/CSE/DCE) | Adjacent loads (`+0x40` i64 / `+0x48` i32 etc.) now merge. Σ fragment LS 2267 → **1534** (−32 %), Σ cycles 2410 → 1922; light-loop shaders 35 → **22** LS cycles (now ~20 FMA, balanced). Registers +1 on some | **52.45 / 52.10 / 52.27** vs `6c` 51.73 / 52.11 / 51.49 (+0.5). PM castle (`run_pm_castle.sh`, PanVK) 10.76 / 10.61 vs 10.48 / 10.50 (+0.2) |

Why the first vectorize misses them: it runs before the late optimize loop, when these loads still sit in different
blocks or have unfolded offsets. Peephole-select / `opt_if` later put them side by side, and nothing re-ran the vectorizer.
Render is correct (`shots/la-6e-end.png`). Env gates: `BIFROST_RP4_LICM`, `BIFROST_RP4_UBO_VEC`, `BIFROST_RP4_UBO_VEC2`
(all default on).

LA frame times on `6e`: p50 16.68 ms. Of 1650 frames, ~1440 take 1 vsync, ~190 take 2, and ~25 take 3. So 12 % of frames
miss vsync, scattered about every 8 frames. The shaders now cost a third less LS time but fps moved only 0.5. That fits the
earlier finding that LA at 0.5x still tops out at ~57.6: the misses come from Eden's serial guest → GPU thread → submit chain
as much as from GPU time.

**LA atom trace on `6e`** (`results/atrace/la-6e`, 3 s, Eden RP4 np8 + noevent + lazy_clear): the fragment slot is busy 2257 ms of 2994
(75 %) and waits on dependencies 644 ms (~4 ms per frame). `stacks.py` puts most of those waits on render-pass openings
(`Scheduler::RequestRenderpass` → vertex/tiler atom, 240 ms) and in-order buffer uploads (`BufferCacheRuntime::CopyBuffer`
line 467, 203 ms), then `TextureCacheRuntime::CopyImage` (72 ms) and query copies (32 ms). Streaming the uniform buffers
(`rp4_ubo_stream`, which fixed BotW's uploads) changes nothing on LA: **6e 52.00 / 52.18 / 52.20 vs 6e + stream 51.80 / 52.19 / 51.84**.
LA's in-order copies are not uniform buffers.

## Metroid Prime Remastered (new, 2026-12-10)
Owner's download (7.26 GB NSP, base v0, key generation 0x0b), copied to internal `Games/switch`, MD5 identical on device.
Boots on the device keys. `harness/run_mpr_bench.sh` starts a new game on slot 1 (Normal), skips to the Frigate Orpheon
landing pad (~4 min from launch, no save needed), walks into the frigate entrance and benches while strafing and firing.

| Run (official Eden app, PanVK `5m`, 720p) | fps | p99 ms | GPU % |
|---|---|---|---|
| Opening cutscene (survey) | 59.91 | 16.7 | 37 |
| Landing pad, walking | 59.96 | 16.7 | 67 |
| Frigate entrance, first visit (shaders compiling) | 57.44 | 33.4 | 72 |
| Frigate entrance, `run_mpr_bench.sh` r1 / r2 | **58.99 / 59.66** | 33.4 / 16.7 | 68 / 62 |

Passes on the global config. The RP4 build (np8 + `rp4_wfi_noevent`) could not be compared: in one run Metroid exited
during the menus and the harness's A presses started Animal Well from the list; in a second run it sat on the difficulty
screen after seven presses (dropped presses). Not pursued, since the official app is already at target.

### LA: what the in-order uploads are (Eden RP4 np9/np10, 2026-12-10)
np9/np10 add two counters to `debug.eden.uplog`: in-order (barriered) buffer copies issued while a render pass is open, and
which buffer-cache caller synchronized the buffer (`Common::Rp4Trace::up_site`, set before every `SynchronizeBuffer`).
LA on PanVK `6e`, Mabe Village walk, per 2 s:

| | count / 2 s |
|---|---|
| in-order synced uploads | 470–760 (~5–7 MB) |
| … issued while a render pass with draws was open | 220–475 (~3 per frame) |
| … of those, from compute UBO / compute SSBO binding | 110–181 / 69–113 |
| … from graphics UBO / graphics SSBO / vertex | 19–54 / 0–31 / 9–63 |

So ~85 % of the "upload splits a pass" cases come right before a **compute dispatch**. A dispatch has to leave the render
pass anyway, so the upload isn't what splits the pass. LA interleaves ~10 compute dispatches per frame with its
graphics passes (atom trace: `vtc ← cmp ← frag` is the main fragment-idle chain). On the Switch that interleave is
cheap. On a tile-based GPU each one ends the pass (tile store + reload) and drains the fragment queue. Fixing it would mean Eden
moving dispatches out from between draws, which needs dependency tracking between the dispatch and the open pass. That is
out of scope here; graphics-binding uploads split only ~0.5 passes per frame. Counters are kept in np10 (prop-gated).
LA's own compute (PanVK `rp4.displog`, per ~0.1 s ≈ 5–6 frames): binary 384 (16x16 groups, 33 per dispatch) 20–24 dispatches,
5632 (64x1, 8 groups) 15–18, 4352 (1x1, 240 groups) 5–6; plus small 1-group helpers. That's ~7 game dispatches per frame.
They are small post-processing kernels over earlier passes' output (the 33-tile 16x16 shape fits a downsample/luminance
step; auto-exposure is what flashed with async GPU on). They read what the preceding passes drew, so they can't be moved ahead
of those passes. The remaining LA gap is structural on this GPU: compute between passes ends each pass and drains the
fragment queue, on top of Eden's serial CPU chain (0.5x still tops out at ~57.6).
**Prop-free LA config for the RP4 app** (np10, PanVK `6e`, per-game `rp4_wfi_noevent` + `rp4_lazy_clear`, async GPU off,
no debug props): 50.93 / 51.17 / 50.89, 5-min soak **50.65** (no freeze, render fine: `shots/la-6elc-soak-end.png`). That's only
~+0.7 over the official app's stock config (50.2), and the RP4 build has LA's intermittent boot race. So LA stays on the
official app; the RP4 config is kept as a scratch file only.

### Eden RP4 np11: stream compute uniform buffers (`rp4_cubo_stream`) — LA 51.2 → 52.5 (2026-12-10)
Eden streams small *graphics* uniform buffers through the mapped stream buffer, but *compute* uniform buffers always take
the cached path: if the guest CPU changed the page, an in-order upload with an `ALL_COMMANDS` barrier pair goes right
before the dispatch, so the dispatch waits for the earlier fragment work and the next pass waits for the copy. np11 adds per-game
`rp4_cubo_stream` (prop `debug.eden.cubo_stream`). It streams compute uniform buffers up to 64 KiB that the GPU hasn't
written, the same way the graphics fast path does (`BindMappedUniformBuffer` + `ReadBlockUnsafe`).
LA, prop-free RP4 config (`6e`, `rp4_wfi_noevent`, `rp4_lazy_clear`, async GPU off), 3 alternating rounds:

| | r1 | r2 | r3 | in-order uploads / 2 s | of which compute UBO |
|---|---|---|---|---|---|
| without | 51.04 | 51.06 | 51.43 | 446–518 | 99–125 |
| `rp4_cubo_stream` | **52.17** | **52.67** | **52.65** | 102–231 | 0 |

Render correct (`shots/la-cubo-6e-lccs-r3-end.png`).
**np12: also stream read-only compute storage buffers — rejected.** In-order uploads drop to 0 per 2 s, but LA froze in 2 of
4 runs (B r2 and C r2: 126 frames, then GPU 0 %). The cause is likely storage data written by the GPU or a copy engine that
the memory tracker doesn't flag, which then gets streamed stale from guest memory. With it on, r1 values were 52.28 (and
52.11 with graphics uniform streaming as well) vs 51.81 / 52.52 without, so there's no clear gain anyway. In np13 it is an
opt-in experiment only (`debug.eden.cssbo_stream=1`); `rp4_cubo_stream` covers just compute uniform buffers.
**np13 (= np11 behaviour; compute SSBO streaming opt-in only)**, LA RP4 per-game config (`6e`, `rp4_wfi_noevent`,
`rp4_lazy_clear`, `rp4_cubo_stream`, async GPU off, no props): **52.36 / 52.87 / 52.66**, 5-min soak **51.51**, no freezes
(every run has a full frame count). Across ~40 RP4-app launches of LA today (np8–np13) none froze, so the old ~1-in-10 boot race
hasn't shown up since np8. This is now LA's config in `configs/per-game-rp4/01006BB00C6F0000.ini`. It's +2–2.5 over the
official app's stock config (50.2), but still short of 60.
Paper Mario castle (`run_pm_castle.sh`, Eden RP4 np13, PM's RP4 per-game config on stock): without `rp4_cubo_stream`
21.49 / 20.44, with 19.33 / 19.90. No gain, so it stays LA-only.

### PanVK `6f`: compute waits from fragment-side barriers go on the fragment atom — no gain (2026-12-10)
The np13 atom trace (`results/atrace/la-np13`) still shows the fragment slot ~23 % idle on dependencies. The top blame is
render-pass vertex/tiler atoms (285 ms / 3 s) that wait on compute-chain atoms (Eden's `CopyImage`, 74 ms; in-order
`CopyBuffer`, 115 ms; dispatches, 49 ms). Eden's `CopyImage` post-barrier only names fragment-side stages (late fragment
tests, color output, compute, transfer). `6f` (`PANVK_RP4_CMPFRAG`, `jm/panvk_vX_cmd_buffer.c` + `jm/panvk_vX_gpu_queue.c`)
uses that: if every compute wait recorded into a render batch came from barriers with no pre-rasterization stage in the
second scope, the batch's vertex/tiler atom no longer waits for the compute atom, and the fragment atom's second dependency
slot joins it instead.
LA (np13 config, 3 alternating rounds): `6e` 52.65 / 52.28 / 52.92 vs `6f` 52.77 / 52.53 / 52.38. No change: the idle
time is the copy itself (it must follow the previous pass's fragment job), not the short vertex job behind it.
LA stays on `6e`.

### LA: what the image copies are (Eden RP4 np14/np15 `debug.eden.copylog`, 2026-12-10)
np14/np15 log each `TextureCacheRuntime::CopyImage` caller and image shapes. In LA, all of them (~210/s, ~4 per frame) come from
`TextureCache::SynchronizeAliases` (`texture_cache.h` `CopyImage` ← `PrepareImage`): format 12 → 12, **dst 160x90, src
192x90**, both 2D, 1 level, 1 layer. The game uses one small post-processing buffer both as 160x90 and as 192x90 (its width
padded to whole GOB columns). With a single block row (block height ≥ 90 rows) the two layouts coincide for x < 160, so the
game can alias them; Eden can't join them (strict size, and different widths have different layouts in general), so it keeps
two host images and copies the newer one into the other each time either is used. Each copy is a compute job between
passes on PanVK, behind the previous pass's fragment job (the `vtc ← cmp ← frag` chain).
Removing it would need the texture cache to render/sample the 160-wide image inside the 192-wide one (framebuffer smaller
than the attachment, sampling with scaled coordinates). That's a large texture-cache change, so it's not done here. LA ends at
**~52.5–52.9** (np13 config); np14/np15 only add the prop-gated log.

## Breath of the Wild: Dynarmic arm64 fast dispatch, local exclusive monitor, and NCE for 36-bit (2026-12-10)
**Correction:** BotW is a *64-bit* program, not 32-bit. It runs on Dynarmic because its address space is 36-bit, and Eden
only allows NCE for 39-bit programs (`Settings::SetNceEnabled`). The in-process profile shows `ArmDynarmic64::RunThread`.

**Settings first** (Eden RP4 np15, PanVK `5m`, `run_botw_bench.sh`, 2 alternating rounds):

| per-game config | r1 | r2 |
|---|---|---|
| `rp4_ubo_stream` (current) | 20.11 | 20.04 |
| + `rp4_wfi_noevent` + `rp4_lazy_clear` + `rp4_cubo_stream` | 20.19 | 20.17 |
| same + `debug.mesa.panvk.ubo.push=0` | 20.43 | 20.38 |

**Profile of the busiest guest core** (np15, `debug.mesa.panvk.prof`, symbolized with the unstripped lib): ~67 % JIT code,
**~9 % `AddressSpace::GetOrEmit`** (an `ankerl::unordered_dense` lookup on every indirect branch: the arm64 backend has
no FastDispatch, it's a TODO upstream), **~8 % exclusive monitor** (`ExclusiveMonitor::ReadAndMark` + `Dynarmic::SpinLock`,
the global lock every LDXR/STXR takes; the arm64 backend never implemented `Unsafe_IgnoreGlobalMonitor`, which is why
`cpu_accuracy=Unsafe` changed nothing earlier), ~7 % `svcSleepThread` / scheduler.

**np16/np17** (eden/README.md #21): fast-dispatch cache in front of `GetOrEmit` (A32 + A64 dispatchers), and a per-core
local monitor + host CAS for exclusives under Unsafe. np16 only did A32, so it didn't apply to BotW; np17 adds A64.
np17 + Unsafe profile: `GetOrEmit` 8.7 % → 1.1 %, spin lock gone. Per-thread CPU (`thr.sh`, same scene):

| thread | np16, cache off | np17, cache + local monitor |
|---|---|---|
| CPUCore_2 | 72.7 % | 67.5 % |
| CPUCore_0 | 66.0 % | 60.2 % |
| CPUCore_1 | 51.2 % | 47.0 % |
| GPU | 71.1 % | 69.9 % |
| VulkanWorker | 50.3 % | 50.5 % |

fps unchanged: 20.1–20.3 on every variant (np16: off 20.14 / 20.13, cache 20.13 / 20.11, cache + Unsafe 20.19 / 20.10;
np17 + Unsafe 20.33). BotW is a 30 fps game, and at 20 fps every frame takes 3 vsyncs (p50 50.0 ms). A frame only gets
faster once all of its serial work fits in 2 vsyncs. Per 50 ms frame the busiest guest core is busy ~34 ms, Eden's GPU
thread ~35 ms, VulkanWorker ~25 ms and the GPU ~39 ms (78 %). Cutting the guest cores by 8 % doesn't change the cadence.
The fast-dispatch cache stays on (default; LA on np21 52.16, no regression); BotW's per-game config is unchanged (no
Unsafe).

**NCE for BotW (np18–np21, `debug.eden.nce36` / `as39`, off by default):** with NCE, Eden maps guest memory 1:1 into the
host and shifts the guest address space by a host reservation ≥ 64 GiB. That only fits the 39-bit layout. Allowing NCE for
the 36-bit program as-is fails to load (code address past the 36-bit end). Giving BotW the 39-bit layout: on NCE it jumps
to address 0 within a second of starting; the same layout on Dynarmic does the same (so it's the layout, not NCE); with the
code kept at the 36-bit address (0x800'0000), Dynarmic gets further and then the game panics after unmapped accesses just
past its modules. So BotW needs its 36-bit layout. Native execution would need NCE support for the 36-bit layout at
host addresses below 64 GiB, working around Android's own low mappings (ART's heap at 0x12c0'0000–0x32c0'0000 and boot
images at ~0x70c0'0000 sit inside the guest's 128 MiB–2 GiB code/stack region). That's a large kernel/memory change and
not done. **BotW stays at 20 of 30.**

### LA: untested Eden settings and async GPU emulation on the RP4 config (2026-12-10)
Eden RP4 np21, LA's RP4 per-game config (PanVK `6e`, `rp4_wfi_noevent`, `rp4_lazy_clear`, `rp4_cubo_stream`, async off),
Mabe Village walk, 2 alternating rounds:

| variant | r1 | r2 |
|---|---|---|
| config as is | 52.79 | 53.19 |
| + `use_optimized_vertex_buffers` (off on Android, always on in desktop Eden) | 52.48 | 52.56 |
| + `skip_cpu_inner_invalidation` | 52.78 | 52.21 |
| async GPU emulation on (screen-recorded) | 48.07, **15.6 flashes per 100 frames** | stopped |

No gain from either setting. Async GPU emulation is now slower as well as flashing, so it stays off. The 40 half-occupancy
fragment shaders on `6e` need 40–52 registers (`results/counters/la-6e-sdb.txt`); fitting 32 would mean spilling 8–20
values inside the light loop, which the `4u`/`4v` occupancy experiment showed costs more than it gains (and faulted). LA
stays at ~52.5–53.

### LA: AFBC on Eden's storage-flagged render targets is back (+3.5 fps), lazy DONT_CARE loads (2026-12-10)
LA at 0.5x now reaches 59.6–59.9 (np21), so at 720p it is limited by GPU pixel work. Two GPU-side levers, Eden RP4 np22,
LA's RP4 per-game config (PanVK `6e`), Mabe Village walk:

| variant | unrecorded r1 / r2 | screen-recorded r1 / r2 | flashes (recorded) |
|---|---|---|---|
| config as is | 52.56 / 52.25 | 50.39 / 50.48 | 0 / 1264, 0 / 1271 |
| `debug.mesa.panvk.afbc.storage=1` | **56.10 / 55.17** (p99 33.4 ms) | **53.99 / 54.30** | 0 / 1356, 0 / 1354 |
| `debug.mesa.panvk.debug=no_crc` | 52.37 / 53.63 | — | — |
| `debug.eden.lazy_dontcare=1` (np22) | — | 52.82 / 51.15 | 0 / 1324, 0 / 1285 |
| both | — | 53.59 / 54.32 | 0 / 1344, 0 / 1355 |

(Screen recording costs ~2 fps on its own.) End-of-walk screenshots match the base.

- **AFBC on storage-flagged colour targets** (the `PANVK_AFBC_STORAGE` hack, off by default since `6a` because it blacked out
  Paper Mario, which really writes such an image from a shader): +3.5 fps on LA and p99 drops from 50 to 33 ms (no more
  3-vsync frames). LA renders correctly with no flashes. Because PM needs it off, it is enabled per game through a driver
  variant: **PanVK `6e-afbc`** = `6e` with the hack's default flipped to on (`debug.mesa.panvk.afbc.storage=0` turns it
  off). LA's per-game `driver_path` points at it; every other game keeps `6e`/`5m`.
- **Lazy DONT_CARE** (Eden RP4 np22, `debug.eden.lazy_dontcare=1`; np23 adds the per-game setting `rp4_lazy_dontcare`):
  when the first draw of a render pass is a ≤ 6-vertex, single-instance, opaque draw (full colour mask, no blend, alpha
  test, stencil or logic op, no fragment discard, shader writes RT 0) into a single colour target with no depth, and the
  viewport and scissor cover the whole surface, the target is loaded with `LOAD_OP_DONT_CARE`, so the tiler skips
  preloading it. It hits LA's bloom/blur chain (320×180, 160×90 … passes, ~130 k passes per run). Worth ~+1.5 alone and
  nothing on top of AFBC (both 53.6 / 54.3 vs AFBC 54.0 / 54.3): with AFBC the preloads are already cheap. Off by default.
- `no_crc` (transaction elimination off): no change.

**Adopted (2026-12-10):** LA's per-game `driver_path` → `Mesa-PanVK-26.3.1-rp4-g77-6e-afbc.zip`, Eden RP4 np23, no props:
**55.51 / 55.33** (p99 33.4 ms, GPU 90–91 %), end screenshot correct.

### LA: what is still uncompressed, and two more Eden experiments (np24/np25, 2026-12-10)
PanVK image log (`debug.mesa.panvk.image.log=1`) on the adopted config: every ≥ 640×360 colour target is AFBC except the
**RGBA16F ones (1280×720, and 1152×648 / 1024×576 when the game's dynamic resolution drops)**, which stay u-interleaved.
Mesa only allows 16-bit-per-channel AFBC from Valhall v10; the G77 is v9. LA already renders other HDR targets as
B10G11R11 (AFBC on).

- **np24 `debug.eden.hdr11` / per-game `rp4_hdr11`**: store RGBA16F images as B10G11R11 (no alpha, no negatives).
  LA renders correctly (tilt-shift blur intact, 0 flashes in 2 × ~1360 recorded frames). Unrecorded, alternating:
  base 55.89 / 55.67 / 56.09, hdr11 55.91 / 56.28 / 56.34 (+0.3); np25 round below +0.9. **Not adopted**: under 1 fps,
  and dropping alpha could break scenes not checked here (only Mabe Village was verified).
- **np25 `debug.eden.drawcopy` / `rp4_drawcopy`**: same-format colour image copies (LA's 160×90 ↔ 192×90 alias copies,
  ~4 per frame) done as a draw (`BlitImageHelper::BlitColor`) instead of `vkCmdCopyImage`, so they stay on the
  fragment slot instead of a compute job between passes. Renders correctly, 0 flashes. No gain:

| np25, unrecorded | r1 | r2 | r3 |
|---|---|---|---|
| base | 55.40 | 55.27 | 55.32 |
| drawcopy | 55.78 | 55.63 | 54.74 |
| drawcopy + hdr11 | 55.72 | 56.69 | 56.27 |

Also seen once: an np24 base run froze at boot (black, 0 fps, no crash log); the next 6 launches were fine.
LA stays at **~55.5** with the adopted config.

### Paper Mario castle: STORAGE usage off the render targets, stock driver (np26, 2026-12-10)
Mali drivers don't AFBC-compress images with STORAGE usage, and Eden adds STORAGE to nearly every colour image. np26
`debug.eden.storagelog=1` logs each image the guest binds as a storage image: in the castle run only two, both 1152×648
(fmt 0 RGBA8 and fmt 21 B10G11R11, the lighting compute's outputs). np26 `debug.eden.rt_nostorage=1` +
`debug.eden.storage_keep=0:1152:648,21:1152:648` drops STORAGE from every other colour attachment image (0 binds of a
dropped image logged; renders correctly). Per-game stock `pin-4`, `run_pm_castle.sh`, alternating:
no-STORAGE 20.71 / 20.00 vs base 19.86 / 20.85 (storage-log baseline run 23.12). **No effect on stock**, so it is not
adopted, and the general "add STORAGE only when first bound as storage" change isn't worth building for PM.

### LA: query results at fences only + skip end-of-atom cache flushes (2026-12-10)
Two older switches LA's config never had: Eden RP4 `rp4_wfi_noquery` (occlusion results synced at fences, not at every
guest WFI; +2 on SMB Wonder) and PanVK `debug.mesa.panvk.rp4.skipcache=10` (skip the L2 clean/invalidate at the end of
fragment and vertex atoms; the subset that rendered correctly on SMB Wonder). LA uses occlusion queries around every clear.
Eden RP4 np26, LA config (PanVK `6e-afbc`), alternating:

| | r1 | r2 |
|---|---|---|
| base | 55.00 | 55.30 |
| `debug.eden.wfi_noquery=1` | 55.77 | 55.80 |
| `skipcache=10` | 55.92 | 56.10 |
| both | **56.61** | **56.88** |

Adopted through the per-game config only (no props): `rp4_wfi_noquery=true` in LA's ini and a driver variant
**PanVK `6e-afbc-sc10`** (`6e-afbc` with the skipcache default 10; `debug.mesa.panvk.rp4.skipcache=0` restores the flushes).
Config route: **56.94** (a second run ended on the game's idle "wake up" screen and doesn't count), screen-recorded 55.01 with
**0 flashes / 1377 frames** (recorded AFBC-only runs were 54.0 / 54.3). Render correct.
5-min soak through the per-game config: **54.59** (p99 33.4 ms; old config's soak 51.51), no freeze, render correct (`shots/la-nqcfg-soak-end.png`). LA is now **~56.9 short runs / ~54.6 soak**.

### LA: older Eden switches re-checked on the GPU-bound config (2026-12-10)
These were tried on LA back when it ran on stock and wasn't GPU-bound. Re-run on the adopted config (np26, `6e-afbc-sc10`,
`rp4_wfi_noquery`), alternating:

| | r1 | r2 |
|---|---|---|
| config as is | 56.80 | 56.39 |
| + `debug.eden.query_nopost=1` | 56.95 | 56.53 |
| + `debug.eden.rp_barrier=1` | 56.13 | 56.67 |
| + `debug.eden.lazy_wfi=1` + `lazy_fb=1` | 56.41 | 54.91 |
| + `debug.eden.capture_images=2` (default 3; same session 56.55 / 56.57) | 56.91 | 56.56 |
| + `debug.eden.capture_images=4` | 56.10 | 55.93 |

No gain from any of them.

### BotW with LA's GPU levers (2026-12-10)
Eden RP4 np26, `run_botw_bench.sh`, per-game config as is (PanVK `5m`, `rp4_ubo_stream`) vs driver `6e-afbc-sc10` (AFBC on
storage-flagged targets + skipcache 10) vs that + `cpu_accuracy=2` (Unsafe, which enables np17's local exclusive monitor):

| | r1 | r2 | GPU load |
|---|---|---|---|
| config as is | 20.24 | 20.22 | 80 / 79 % |
| `6e-afbc-sc10` | 20.23 | 20.36 | 71 / 76 % |
| `6e-afbc-sc10` + Unsafe | 20.48 | 20.47 | 74 / 76 % |

The driver cuts GPU time per frame from ~40 to ~37 ms and the shrine renders the same, but every frame still takes 3 vsyncs
(p50 50 ms). The Eden GPU thread (~35 ms per frame) is the other stage above 33 ms; its `HLE_DrawIndexedIndirect::Fallback`
share is simply the inclusive draw path (`DrawManager::DrawIndex` → `GraphicsPipeline::Configure`), not extra work.
BotW's config is unchanged; it stays at 20 of 30.

### LA: where the GPU time goes on the adopted config (2026-12-10)
Eden RP4 np26 + PanVK `6e-afbc-sc10`, Mabe Village walk.

- **Clock:** `harness/bench.py` now also samples `/sys/class/misc/mali0/device/clock` (`gpu_mhz_avg` / `gpu_mhz_min`).
  During the walk the GPU sits at its top OPP, **836 MHz** (min 836), at 90–92 % load, 56.3–56.6 fps. DVFS is not the limit.
- **Pass profile** (`debug.eden.gpuprof=1`, `results/trace/la-gpuprof2`). The timestamps serialize the GPU, so that run
  drops to 38.7 fps; the shares still hold. The summed pass time is 19.8 ms per frame:

| Passes | per frame | GPU ms per frame |
|---|---|---|
| 1280×720, colour + depth (main scene, 2 framebuffers) | 3.0 | 7.94 |
| 1280×720, one colour target (post-processing) | 13.7 | 4.99 |
| 2048×2048 depth (shadow map, already AFBC D24S8) | 1.0 | 2.69 |
| 512×288 … 40×22 (blur chain) | ~27 | ~3.0 |

- **Hardware counters** (`tools/malicnt`, 200 ms samples over 10 s, `results/counters/la-cnt26b.bin`), per frame, next to
  the 12-07 captures:

| per frame | now (56.3 fps) | PanVK `4t` (37.2 fps) | stock Arm (43.7 fps) |
|---|---|---|---|
| GPU_ACTIVE | 13.4 M cycles (16.0 ms) | 16.1 M | 13.1 M |
| FRAG_ACTIVE (9 cores) | 98.0 M | 111.1 M | 83.3 M |
| COMPUTE_ACTIVE (9 cores) | 19.3 M | 18.2 M | 15.2 M |
| quads rasterized / EZS-killed | 9.27 M / 1.89 M | 12.4 M / 3.94 M | 14.8 M / 3.89 M |
| FMA / CVT / SFU warp instructions | 25.7 / 16.2 / 2.8 M | 25.3 / 19.6 / 2.6 M | 26.5 / 19.1 / 2.3 M |
| external read + write | 120 MB | 130 MB | 180 MB |

  Per frame, PanVK's GPU time now nearly matches stock's (13.4 vs 13.1 M cycles) and it runs 13 fps faster. The arithmetic
  units issue on ~21 % of core cycles (two engines per core), and bandwidth is ~6.7 GB/s. So the fragment shaders are
  **latency-bound**: cores wait on texture, varying and UBO loads with too few warps resident to hide them. PanVK still
  spends ~18 % more fragment cycles than stock for a similar instruction count.
- **Why occupancy can't simply be raised:** shaderdb on `6e-afbc-sc10` (`results/counters/la-6e-sc10-shaderdb.txt`):
  81 of 178 fragment shaders use more than 32 registers (half occupancy). Liveness on the post-RA IR of the heaviest one
  (1234 instructions, 49 registers, light loop) shows:
  - 30 registers are live across the whole loop:
    - the world position varying (3)
    - 15 surface terms computed before the loop (normal, view vector, material factors)
    - 8 light accumulators and counters
    - 4 others
  - The loop body peaks at 45.
  - Getting to 32 would mean spilling or rematerializing ~13 values per iteration. The load/store unit is already the
    co-bottleneck (17 LS vs 24 FMA cycles), and the 4u/4v spill experiment faulted on the device.
  - Not pursued.
- **Compute is not the lever.** Eden RP4 np27 adds compute dispatches to the pass profiler
  (`results/trace/la-gpuprof27`). The game's own dispatches take ~0.6 ms per frame (a 20×12-group dispatch ~0.26 ms,
  the rest small). PanVK atom trace (`tools/atrace`, 3 s): the compute slot is busy 136 ms (~0.8 ms per frame) in all.
  Most of the counters' COMPUTE_ACTIVE is vertex shading, which runs as compute warps on Valhall.
- **The fragment slot waits ~17 % of the time** (497 ms of 2993 in the atom trace, ~3 ms per frame), mostly on the
  next render pass's vertex/tiler job. Narrowing Eden's post-pass barrier (`debug.eden.rp_barrier=1`) leaves the same
  dependency chains (557 ms).

### PanVK `6g`: up to 16 tiler heaps — LA +1.5–2 fps (2026-12-10)
On the JM path, a render pass's vertex/tiler job waits for the fragment job that last used the same tiler heap
(`half_frag_atom[heap_half]`), so the heap count is how many passes the vertex chain can run ahead. `g77-3j` raised it
from 2 to 4. LA has ~51 render passes per frame, many tiny ones. `6g` allows 2–16 heaps (`PANVK_RP4_HEAPS` /
`debug.mesa.panvk.rp4.heaps`, default still 4; 512 MiB of GPU VA each, committed on fault; per-heap TLS/WLS slots up to 16).

Same driver binary, AFBC-storage + skipcache 10 set by prop, alternating:

| tiler heaps | r1 | r2 | more |
|---|---|---|---|
| 4 | 55.66 | 55.86 | |
| 8 | 57.60 | 57.23 | 57.17 / 57.82 / 57.28 / 56.82 / 56.52 / 56.75 / 57.30 |
| 16 | 57.65 | 57.62 | |

(A first "12/16" round silently ran 8 heaps: Eden reuses the extracted driver when a zip keeps its name, so test builds
need a new zip name.) LA's per-game driver is now `6g-afbc-sc10-h16` (AFBC on storage-flagged targets, skipcache 10,
16 heaps baked in). `panvk/0003-rp4-g77-perf-cumulative.patch` is now `6g`.

On the device with Eden RP4 np30 (2026-12-10 afternoon): Mabe Village walk **57.25** (GPU 91 %), a second run 55.69
(an unrelated 2.5 GB adb transfer was running), the flash-check recording 53.25 with **0 flashes**, and a **5-minute soak
55.19** (the `6e-afbc-sc10` config soaked 54.59). Still short of 60.

**Narrow post-pass barrier re-checked on the 16-heap config (2026-12-11):** Eden RP4 np34 + per-game
`6g-afbc-sc10-h16`, Mabe Village walk, alternating `debug.eden.rp_barrier` 0/1: off 57.47 / 57.34 / 56.81, on
56.73 / 57.14 / 56.78 (GPU 91 %, 836 MHz throughout). No gain: PanVK's JM scheduler already lets a pass's vertex/tiler
job run ahead of barriers that only wait in fragment stages (`rp4_barrier_waits_frag`), so narrowing Eden's
destination stages changes nothing. Not adopted.

## Eden built for Cortex-A78 at -O3 (np36), and a third-party PanVK "RP4Pro-rc9" build (2026-12-11)

**np36** = np35 with the native code compiled `-mcpu=cortex-a78 -O3` instead of generic ARMv8 `-O2`
(`./gradlew … -PRP4_CPU=cortex-a78`; the RP4 Pro's big cores are Cortex-A78, the little ones A55, both ARMv8.2 with LSE
atomics). The target was BotW, whose limit is Eden's GPU thread with a diffuse CPU profile. Alternating APKs
(`adb install -r -d`), Shrine of Resurrection walk:

| | np35 | np36 |
|---|---|---|
| BotW, normal (game picks swap interval 3) | 20.19 | 20.22 |
| BotW, `debug.eden.swap_cap=2` (throughput diagnostic) | 22.06 / 22.07 | 22.03 / 22.11 |

No gain, so the GPU thread's cost isn't instruction-level (it's memory traffic, locks and allocation). np35 stays.
Two runs where an earlier A/B overlapped a later one on the device were discarded.

**PanVK-RP4Pro-rc9** (from the owner; `meta.json`: "Mesa 26.3.0-devel (git-904876b38c8, rp4pro-rc9)", author
panvk-kbase-android, built 2026-12-11). It is a kbase/JM build of the same fork family as ours, with many extra options
(`PANVK_JM_*`, `PANVK_CPU_PLACE*`, `PANVK_ANDROID_PRESENT_THREAD`, …); its source commit isn't in the public fork. Swapped
into each game's per-game config, alternating with the live config:

| game | live config | rc9 |
|---|---|---|
| Link's Awakening (live: `6g-afbc-sc10-h16`) | 55.61 / 57.09 | crashed to the launcher both times |
| MK8D race, 2 × 30 s (live: global `5m`) | 35.63, 44.05 / 45.06, 26.43 | 27.54, 26.94 / 41.20, 26.40; more road speckle (`shots/mk8d-rc9-alt-r1-end.png`) |
| LEGO Horizon (live: global `5m` + Eden switches) | 26.83 / 27.07 | didn't reach gameplay either time |

Not usable on this setup. Our builds stay.

## Metroid Prime Remastered: morph ball re-check on a new game (2026-12-11)

With the owner's OK, a new Normal game was started in **slot 2**. Slot 1, the owner's Tallon IV save, was not touched:
it was backed up first, and `save.bin` still hashes the same afterwards. The new game hasn't saved yet. Setup: np35, PanVK `6i`.
On the Frigate Orpheon landing pad, using `run_mpr_ball.sh`'s roll pattern:

| | fps | p50 ms | p99 ms | GPU load |
|---|---|---|---|---|
| first person | 59.97 | 16.66 | 16.68 | 47 % |
| morph ball, run 1 | 52.90 | 16.66 | 49.97 | 78 % |
| morph ball, run 2 (warm) | 52.96 | 16.66 | 49.98 | 81 % |
| morph ball, run 3 (warm) | 52.70 | 16.66 | 49.98 | 81 % |

Of the 1124 frames in run 3, 984 took one vsync, 124 took two and 16 took three. Warm runs are no better than the
first, so the drops aren't shader compilation. They are GPU frames running just past 16.7 ms in ball mode (the ball's
effect draws; see the evening entry below). This matches the earlier 52.5 on the owner's save, so nothing has regressed.
Still short of 60.

### Morph ball: capture after the draw, with job dependencies instead of barriers (PanVK `6x`, 2026-12-11)

This tries the first "possible next step" from the evening entry below. With `PANVK_RP4_XFBLATE=1`, a GS draw that is also
rasterized emits its generated draw first and its three capture jobs (count, scan, emit) after it. The capture jobs no
longer use JM barriers: the count job depends on the GS job, the scan on the count, the emit on the scan. That lets the
draw's vertex/tiler work run alongside the capture. The next draw's producer job is still a barrier, so it waits for both
(they share the arena). If the draw splits the batch, the capture falls back to barrier jobs.

With `debug.mesa.panvk.rp4.xfblog=1`: all ~300 captures per second took the new path (no rasterizer-discard draws; GS
max 3 vertices, ~4k input vertices per draw, max 32k). Landing pad, new slot-2 game, 20 s each:

| | ball | first person |
|---|---|---|
| `6i` (capture before the draw, barriers) | 52.9 / 52.96 / 52.7 | 59.97 |
| `6x` with `XFBLATE=1` | 50.68 / 52.11 / 52.06 (GPU 80–83 %) | 59.97 |

No gain. Overlapping the capture with its own draw hides almost nothing. The capture chain still has to finish before the
next draw's producer job can reuse the arena, so the serial path per GS draw is unchanged. The option stays in the tree,
default **off**, and Metroid stays on `6i`. A real fix would need a records buffer per GS draw, so the next draw doesn't
have to wait for the capture; that means reworking the gpu_prerast arena layout. A control run of `6x` with the option off
was not done: the result was no better with it on, so there's no gain to confirm.

### Morph ball: what ends the GPU batch at every effect draw (PanVK `6y`–`6z4`, Eden np37, 2026-12-11)

Next, the batches. Driver logging (`PANVK_RP4_XFBLOG`, then `PANVK_RP4_CLOSELOG` + return-address symbolization) showed
that **every one of the ~300 GS + transform feedback draws per second ends up in a batch of its own**. So the
dependency tricks above had nothing to overlap with. Two causes, from the driver and Eden traces:

1. Before each resumed `vkCmdBeginTransformFeedbackEXT`, Eden records a `TRANSFORM_FEEDBACK → TRANSFORM_FEEDBACK`
   counter barrier. PanVK JM implements every pipeline barrier by closing the batch. `6z3`/`6z4` add
   `PANVK_RP4_XFBBAR=1`, which skips the split for barriers between transform feedback stages on the counters only. That is
   safe on v9 JM: the counter loads and stores and the captures are all barrier jobs in the same vertex/tiler chain. Log:
   ~330 skipped barriers per second.
2. The batch still ended at **`vkCmdEndRendering`** after every effect draw. Eden's trace (`debug.eden.trace`, `RpEnd` reasons)
   has ~1000 render pass ends per second in morph ball. Most come back through `Maxwell3D::ProcessMethodCall` (a tail call: the
   guest fragment barrier or similar). There are also a few hundred each from `GraphicsPipeline::Configure`, `NotifyWFI` and buffer copy barriers.
   The transform feedback report the game writes after each effect draw also ended the pass (`WriteCounter` → copy the
   counter outside the render pass). **Eden np37** adds `debug.eden.tfb_inpass=1`, which ends transform feedback straight
   into the query bank slot inside the pass and resumes from there.

Other things tried in the same sessions, all on the landing pad in the slot-2 game (20 s each, `ball1/2/3`):

| build | ball | first person |
|---|---|---|
| `6y` with `GSDEP=7` (GS prologue fill without barrier, strip table and next VS job on job dependencies; the VS part never applied because the batch always ended) | 51.13 / 51.02 / 52.19 | 59.93 |
| `6z3`, `XFBBAR` on | 54.48 / 52.86 / 53.27 | 59.83 |
| np37 + `6z4` (`XFBBAR` + `tfb_inpass`) | 54.65 / 55.92 / 55.54 | 60.02 |
| np37 + `6z4` + `debug.eden.lazy_fb=1` | 51.97 / 52.98 / 53.41 | 60.02 |
| **A/B, back-to-back sessions:** np35 + `6z4` | 52.33 / 52.68 / 53.07 | 60.02 |
| **A/B:** np37 + `6z4` | 51.12 / 53.84 / 53.69 | 60.02 |

The 55.5 session didn't repeat. Session-to-session spread is about ±1.5 fps, and the back-to-back A/B shows no real gain.
Even with both changes, the pass is still ended once per effect draw (the closelog still attributes every close after a
GS draw to `CmdEndRendering`; the remaining reason is the guest-side barrier, and `lazy_fb` didn't help). Everything new
stays in the trees, **default off**: `PANVK_RP4_XFBLATE`, `PANVK_RP4_GSDEP`, `PANVK_RP4_XFBBAR`, `debug.eden.tfb_inpass`.
Metroid stays on np35 + `6i`. The owner's slot-1 save `save.bin` has the same md5 as its backup after all of these sessions.
Driver zips `6x`–`6z4` are in `~/Developer/eden-rp4-apks/drivers/` (not adopted), and the np37 APK is in `~/Developer/eden-rp4-apks/`.

## Metroid Prime Remastered: out-of-memory system restarts, fixed in Eden RP4 np30 (2026-12-10)

The owner reported that Metroid crashes after a few minutes and the handheld restarts. It is not a kernel reboot (uptime
keeps counting). Android's low-memory killer runs out of other things to kill and takes down `system_server`, which
restarts the whole UI. Memory traces (`harness/mpr_memwatch.sh`, samples every 3 s, force-stops Eden when free memory
drops below 1.5 GB) are in `results/memwatch/`.

Two separate causes:

1. **Boot: ~3 GB of guest heap written with zeros.** `HostMemory::ClearBackingRegion` cleared freed guest memory with
   `memset`, which makes every page resident in the shared memfd. MPR clears ~3 GB at boot. np28 drops those pages with
   `madvise(MADV_REMOVE)` instead: the backing's shmem after boot goes from ~5 GB to ~1.9 GB. Not enough on its own, because
   free memory still collapsed about 2.5 minutes in (`mpr-np28.tsv`, 248 MB free when the guard stopped it).
2. **Opening cutscene: a 4 GiB transform feedback buffer.** The game binds transform feedback buffer 0 with size
   `0xffd40000`. The buffer cache creates a host `VkBuffer` of that size, VMA gives it dedicated memory, and PanVK commits it,
   about 4.6 GB of RSS on `/dev/mali0`. Found with np29 `debug.eden.memlog` and a PanVK debug build that logs the call stack
   of every large BO (`UpdateTransformFeedbackBuffer` → `FindBuffer` → `CreateBuffer` → `vmaCreateBuffer`, 4093 MiB). With
   the bolog driver the 4 GiB allocation failed outright and Eden crashed instead.

np30 clamps transform feedback bindings of 64 MiB or more to the GPU-mapped contiguous range, capped at 64 MiB. Vertex
buffers are already clamped the same way. For MPR the range is `0x7c0000` (7.75 MiB).

| Build | Result |
|---|---|
| before the fixes | free memory 710 MB at 152 s, then the guard stopped it |
| np28 (MADV_REMOVE only) | 248 MB free at 153 s |
| **np30** | **16.5 min (boot, cutscene, ~12 min walking and firing): free memory steady at 2.0–2.1 GB, Eden RSS 4.7 GB** |

Frigate bench (`run_mpr_bench.sh`), Eden RP4 np30, global PanVK `5m`: **59.22 / 59.56** (p50 16.66 ms, GPU 74–76 %,
836 MHz). It renders normally after the clamp (`shots/mpr-mem30-end.png`). The official Eden app has no fix, so MPR has to
be played in the RP4 app.

**Performance mode had reset.** The first two np30 benches gave 48.6 / 47.5 with the GPU stuck at 512 MHz.
`settings get system performance_mode` returned 1 (Standard) rather than 2 (High Performance), probably reset by one
of the `system_server` restarts. Setting it back to 2 (fan mode 5) brought the GPU back to 836 MHz and MPR back to 59.2 / 59.6.

## Metroid Prime Remastered: morph ball frame drops, settings not saving, artifacts (2026-12-10 evening)

The owner reported three things after playing on np30: frame drops when switching to the morph ball, single-frame screen
artifacts "farther into the level", and Eden settings (the game library setting) not being saved.

**Settings not saving: caused by this harness, now fixed.** Files pushed with `adb push` are created owned by `shell` with
mode 644. Eden runs as its own app user (in group `ext_data_rw`), so it could read `config.ini` and the per-game inis but
not write them back, and setting changes were lost. `harness/setcfg.py` and `harness/la_sdb.sh` now `chmod 664` after
every push, and `config.ini` plus every `custom/*.ini` in both apps were fixed on the device. Eden has since rewritten the
Metroid ini itself, so writes work again. Not a user error.

**Morph ball: transform feedback capture.** `harness/run_mpr_ball.sh` (new game → Frigate Orpheon landing pad, 20 s
rolling in the ball, then 20 s walking in first person; Y toggles the ball; the first press right after the cutscene can
be dropped, so the script waits 5 s first):

| Driver (Metroid per-game) | Ball | First person |
|---|---|---|
| `6h7` (6g + bbox + stream mask; same as before for capture) | 31.27 (p50 33.3 ms, GPU 90 %) | 59.97 |
| `6h6` + capture skipped (`noxfb`; renders without the effect's captured geometry) | 60.02 (GPU 63 %) | 60.02 |
| `6h13` multi-workgroup capture, 3 jobs | 54.64 (p50 16.66, GPU 79 %) | 59.97 |
| `6h16` count+scan fused (L2 atomics) | 53.38 | 57.72 |
| **`6i` (3 jobs, bbox on; final)** | **52.53 (p50 16.66)** | **60.02 (GPU 48 %)** |

What the ball does: ~190 (at 30 fps; ~340 at 55 fps) draws per second run a geometry shader (max 3 vertices, 1
invocation, 3 outputs, up to 34k input vertices) with transform feedback on. PanVK v9 emulates the GS and the capture
in compute jobs, and `panlib_xfb_capture` ran as one 256-thread workgroup walking every GS slot (~126 serial
iterations of dependent global loads per draw). An atom trace put 2.4 s of 4 s of GPU compute in the batches that
follow Eden's `BeginTransformFeedback` barrier. Scanning only the streams that are used (`6h7`) changed nothing; the
serial walk is the cost.

`6h8`+ replaces it, for direct GS draws whose captured outputs go to one stream, with three barrier jobs:
`panlib_xfb_gs_count` (one thread per GS slot counts its primitives; workgroup exclusive prefix plus a per-workgroup sum),
`panlib_xfb_gs_scan` (one workgroup scans the sums, snapshots and advances the buffer offsets, updates the queries) and
`panlib_xfb_gs_emit` (one thread per slot writes its primitives at its global index). Same order and the same per-buffer
bounds check as before. Anything else (indirect draws, several streams, no GS) still uses the old kernel.

The first version (`6h9`–`6h12`) lost the device ~90 s into the cutscene, every time on the first draw of a new GS
(record stride 32, 3 outputs, captured into a stride-12 buffer): `Unhandled Page fault ... READ` at a garbage address
`0x76…`, from the count job (identified by extending the failed-atom chain dump to print the first job that had not
completed). The walk kept per-stream state in dynamically indexed private arrays, which go to the stack (TLS 0x1f0 /
0x270 bytes per thread). With one workgroup this had worked; across all cores it read garbage vertex indices. `6h13` walks
only stream s0 with scalars: no TLS in any of the three kernels, and no faults since (10+ runs, incl. the 50 s
recordings and the Tallon save).

Where the remaining ~5 fps go (`debug.mesa.panvk.rp4.xfbmw` cost modes, ball): nothing captured 59.93 (GPU 65 %);
count+scan only 55.89; full capture with the offsets put back afterwards 52.52. So it is the capture jobs themselves,
not the extra geometry drawn from the captured data, and folding the scan into the count job (`6h16`) did not help
either: the cost is in having two more barrier jobs per GS draw (~6.5 per frame) rather than in their work. Possible next
steps: express the capture's dependencies with JM job dependencies instead of full barriers, or do the counting in the GS
kernel itself.

Also in `6i`: **fragment job bounds shrunk to the draws' scissor union** (`rp4_dbox`, default on in `6i`): a pass that
only draws into part of the target no longer has its whole framebuffer loaded and stored. First person in Metroid:
GPU 75.8 % → 47.5 %, 59.0 → 59.97 fps; 38.7k of 553k fragment jobs were shrunk, 728M of 824M tiles skipped. It did not
help the ball. Requires a single viewport, no CLEAR loads and 1 sample.

**Artifacts.** The owner's recordings show single frames with saturated magenta/blue garbage along edges and some solid
red/blue/green blocks (13:07 clip: frames ~115–141 and ~377–430). `tools/magenta.py` (counts frames with saturated
magenta/blue pixels) finds 28 such frames in that clip. On `6i`: **0 of 2838 frames** in a 50 s landing-pad recording
with four morph ball toggles (56.76 fps), and **0 of 3395 frames** in 60 s on the owner's own save in Tallon Overworld
(walking, looking around, ball toggles; 56.1 fps, GPU 70 %). The owner had been on the global `5m` driver. The comparison
recording on `5m` ended on a paused screen, so whether `5m` alone produces them is not confirmed. Recordings are in
`results/rec/` (gitignored).

Device state: Metroid's per-game ini in Eden RP4 uses `Mesa-PanVK-26.3.1-rp4-g77-6i.zip`
(also in `~/Developer/eden-rp4-apks/drivers/`), the owner's save (Tallon Overworld, 19916 bytes) is restored and
unchanged (md5 checked), and no debug properties are left set for these tests.

**Keys update: MK8D and LEGO Horizon now boot.** Another session added the missing key entries (incl. `master_key_11`) to
both apps. After restarting Eden RP4: Mario Kart 8 Deluxe reaches its title screen at 59.9 fps
(`shots/mk8d-keys-boot.png`), LEGO Horizon Adventures reaches its data-consent screen at ~57 fps
(`shots/lego-keys-boot.png`). Neither is benchmarked in gameplay yet.

## BotW: the game picks 20 fps itself; Eden's GPU thread is the real limit (2026-12-10 night)
Eden RP4 np31–np33, `run_botw_bench.sh`, BotW per-game config (PanVK `5m`, `rp4_ubo_stream`), Shrine of Resurrection walk.

The np7 trace (`results/trace/botw-np7-ubo64k-tr`) showed the guest blocked in `DequeueBuffer` ~36 ms of every 50 ms
frame. The suspected cause was Eden holding each composited buffer for `swap_interval` vsyncs.

| build / switch | fps | notes |
|---|---|---|
| np31, `debug.eden.hwc_early=0` / `1` (release right after composite) | 19.98, 20.20 / 20.11, 20.17 | release works (no held buffers in the trace), but Dequeue still waits 37 ms |
| np32 trace (slot + pacing detail in the markers) | 20.14 | composer skips at `since = 2`, acquires at `since = 3` on every frame: **BotW queues with swap interval 3 (20 fps) on its own** |
| `fast_gpu_time` 1 / 2 | 20.95 / 20.38 | the game still picks interval 3 |
| np33 `debug.eden.swap_cap=2` + early release / cap only | **22.15** / 22.02 | Dequeue wait gone (0.01 ms); frame interval p50 42.8 ms, uneven (28–60 ms) |
| np33 cap 2 at 0.5x (diagnostic, 720p restored) | 23.28 | GPU 74 %, so barely resolution-bound |

With the cap, the trace shows the real throughput limit: Eden's GPU thread is busy **~38–41 ms per frame** (GPU 82–84 %,
~38 ms). In-process profile of the `GPU` thread (`results/prof-botw-np33-cap2.txt`, 2,357 samples) is diffuse:
`DmaPusher::Step` 58 % inclusive, `GraphicsPipeline::Configure` 46 % (via `HLE_DrawIndexedIndirect::Fallback`),
uniform-buffer binds 14 %, memcpy ~6 %, libc 21 % self (memcpy, mutexes, allocation); no single hot spot. 30 fps needs every stage
under 33 ms. That means ~20 % off Eden's per-draw path, not a switch.
**Not adopted:** `swap_cap` makes BotW present faster than the interval it asks for (+2 fps, uneven pacing) and may
speed up game time, since the game set interval 3. `hwc_early` stays off (no gain). **BotW stays at 20 of 30.**

**Re-profiled on np35 (2026-12-11, no swap cap, 20.09 fps, `results/prof-botw-np35.txt`, GPU thread 2,006 samples):**
still diffuse. Inclusive: `DmaPusher::Step` 54 %, `GraphicsPipeline::Configure` 44 % (via
`HLE_DrawIndexedIndirect::Fallback`, the ordinary direct-draw path), uniform-buffer binds 14 % (`BindHostGraphicsUniformBuffer`
11 %, mostly memcpy of guest UBO data, `ReadBlockUnsafe` 7 %), vertex/index binds 11.5 %, `CurrentGraphicsPipeline` 5.5 %,
texture-view fill 4.9 %. Self time: libc 26 % (memcpy 7 %, mutex lock/unlock ~5 %, allocation ~2 %), `DmaPusher`
command parsing ~7 %, and a long tail under 2 % each. Getting the frame under 33 ms (the game then picks swap interval 2)
needs ~20 % off this whole path. No single change gets there: it would mean reworking Eden's per-draw state tracking
(UBO copies, buffer-cache lookups, locks), a multi-day Eden project with an uncertain result. BotW stays at 20 of 30.

## Mario Kart 8 Deluxe: race numbers and PanVK white speckle (2026-12-10 night)
Bootable since the owner's keys update. `harness/run_mk8d_race.sh` (Grand Prix, Mushroom Cup, Mario Kart Stadium; 3 × 30 s
driving with A held; `INTRO=1` screenshots the race intro instead; `harness/ingame.sh` stops the run if Eden left the
game). Eden RP4, global PanVK `5m`:

| run | r1 | r2 | r3 | notes |
|---|---|---|---|---|
| `5m` (`PROF=1`) | 42.87 | 27.56 | 46.85 | GPU 51–69 %; no thread saturated (CPUCore_0 52–62 %, GPU thread ~30 %); RAM nearly full, swap in use |
| earlier `5m` runs | 44.28 / 28.18 | 41.34 / 28.72 | 44.82 / 41.65 | frequent "Building shaders" |
| stock pin-2 | 23–26 | crash | | |
| 0.5x | — | — | — | device loss right after boot (`BlitScaleHelper: Device does not support scaling format 95/96`) |
| upstream PanVK 26.3.1 | — | — | — | crashes before the race |

(An earlier "0.5x = 60 fps" result was Celeste: MK8D had crashed and the harness's A presses launched another game.)

**White speckle:** on PanVK, roads, karts and walls glitter with white pixels, and bright scenes show a blown-out glare
(`shots/mk8d-5m-c-end.png`, `shots/mk8d-5m-intro6.png`). The stock driver renders the same intro clean
(`shots/mk8d-stock-start.png`). Ruled out:
- Compiler optimizations: `BIFROST_MESA_DEBUG=noopt`, caches off; speckle stays.
- BC texture emulation: already off on the G77 (`panvk: BC emulation off` in the log), and `no_bc_emul` doesn't change it.
- fp16 overflow: `6j` `debug.mesa.panvk.rp4.rtclamp=2` clamps fragment colour outputs to ±65504 and NaN → 0. The speckle
  stays, it just turns yellow; the NaN step also tints the whole frame, so some float outputs carry non-colour data.
  `rtclamp` stays off by default.

- Serialized GPU work (`PANVK_DEBUG=sync`) and AFBC/CRC off (`noafbc,no_crc`): speckle stays, so it isn't a
  synchronization race or framebuffer compression.
- fp16 math: PanVK doesn't expose `shaderFloat16` (Eden logs it), so Eden already emulates half-precision guest math in fp32.
- Denormals: `6k` `debug.mesa.panvk.rp4.ftz=1` runs every shader in FP32 flush-to-zero mode (DX11), like the stock
  driver presumably does (PanVK's default is preserve). Speckle stays (`shots/mk8d-6k-ftz1-intro6.png`).

Same-scene comparison, start line: the stock driver draws Mario's kart with dark tyres and no glitter
(`shots/mk8d-stock-intro5.png`); PanVK draws white glitter on tyres, kart bodies, signs and road. Something per-pixel in
the material or reflection shading differs, possibly a bright environment/reflection sample. Next step would be a
per-pass capture to find the draw, which is a bigger job. Not fixed yet.

**More MK8D sparkle tests (2026-12-11):**
- Measured, same start-line frame, stock vs PanVK: road, sky and banners match within ~1–5 levels (same exposure),
  but the kart is +30 levels brighter (clipped pixels 5.4 % → 11.4 %) and the water +17. Only shiny surfaces
  differ, so it's the reflection/specular term, not tone mapping or bloom.
- Stock also shows white highlights on the tyre treads up close; PanVK has more of them and they're brighter.
- Our default-on PanVK patches are not the cause. Each of these runs still sparkles:
  - native subgroup shuffle off (`debug.mesa.pan.native.shuffle=0`)
  - LICM, UBO load vectorization (`ubo.vec`, `ubo.vec2`), UBO bulk/cache, 64-bit constant FAU and UBO push all
    off at once
  Both runs had shader caches disabled.
- Eden's device report shows the *stock* driver lacks dual-source blending, demote-to-helper, clip/cull distances,
  logicOp, multi-viewport and others. PanVK has all of them (it lacks only `shaderFloat16`), so Eden takes different
  shader paths on the two drivers. np34 `debug.eden.stocklike=31` makes the profile match the stock driver's: the
  sparkle stays. The difference is inside the driver for the same work.
- Not BC6H decoding (native in hardware) and not anisotropic filtering (globally off).
- Next step, if it's worth it: a PanVK switch that paints a hash-selected subset of fragment shaders magenta, to
  bisect which shader draws the kart and inspect its NIR. Parked; MK8D also stays well short of 60 fps.

**Race fps experiments (2026-12-11, Eden RP4 np34, global `5m`, 3 × 30 s windows per boot):**

| per-game setting | round 1 | round 2 |
|---|---|---|
| none (base) | 43.31 / 42.30 / 48.24 | 41.39 / 42.34 / 49.00; 59.99 / 43.14 / 27.60 |
| `rp4_wfi_noquery` + `rp4_query_nopost` + `rp4_wfi_noevent` (the SMB Wonder set) | 43.41 / 30.47 / 47.70 | 44.69 / 36.07 / 49.28 |
| `use_asynchronous_shaders` | 44.44 / 30.31 / 46.71 | (run stuck in menus, excluded) |

Neither helps. Runs where the harness was still in menus (60 fps at GPU ~35 %) were excluded. The frame-time shape
explains it: most windows have a 16.66 ms median, but whole windows drop to a 33.3 ms median at GPU ~60 %. On
those stretches of track each frame needs a bit more than 16.7 ms, so vsync halves the rate. They aren't
shader-compile hitches (async shaders don't remove them) and they aren't query stalls. Reaching 60 there needs
~20–30 % less per-frame work, and no single thread is saturated. MK8D stays at ~28–49.

**VSync mode (2026-12-11, global `5m`, per-game `use_vsync`, race 3 × 30 s):** Mailbox 59.77 (r1, probably
still in the start sequence) / 43.73 / 29.18; Immediate 43.18 / 28.19 / 27.43. Same as FIFO (28–49). The slow stretches
keep a 33.32 ms median even with Immediate, so the drop from 60 to 30 is the game's own pacing (it waits for the next
emulated vblank), not Eden's presentation. Eden's `frame_pacing_mode` is ignored on Android API ≥ 30
(`vk_swapchain.cpp`). Not adopted.

**Sparkle traced to the specular/reflection pass (2026-12-11, PanVK `6m`–`6o` shader marking):**
- `6m`/`6n`: `debug.mesa.panvk.rp4.fsmark.n/.k` paints fragment shaders whose SPIR-V blake3 mod N == K magenta;
  with N = 1, `.fsmark.file=<path>` marks only the 8-hex-digit hashes listed in that file. Every fragment shader is
  logged as `rp4 fsall`. `6o`: `.fsmark.dump=<dir>` writes the listed shaders' NIR to `<dir>/fs-<hash>.nir`
  instead of marking them. Scripts are in `tools/fsmark/`. Shader caches must be off.
- MK8D compiles 942 unique fragment shaders, all at boot (Eden prebuilds its cached pipelines). An automated
  bisection (`tools/fsmark/fsbisect.py`) hit the 2-hour task limit. By then it had found the full-screen passes
  (`00000000` = driver/Eden internal, `f8b0a1c8`, `32d0c795`) and a 15-shader set that removed the kart's shine.
  Manual halving 15 → 8 → 4 → 2: replacing shaders `dfada20d` + `f6d0f03b` removes all specular shine (no cap
  highlight, matte tyres) without any visible magenta (`shots/mk8d-specular-crop.png`: unmarked PanVK | those
  two marked | stock).
- **The stock driver also draws white tyre-tread and cap highlights.** So the "sparkle" is the game's real specular,
  not PanVK garbage; PanVK's specular is brighter (+30 levels on the kart). NIR in `results/mk8d-shaders/`:
  - `dfada20d` samples a cubemap at a UBO-given LOD (`txl` cube) and encodes it as RGBM (rgb / M; alpha =
    exp2(log2(sat(M · 1/x)) · 1/c), with M quantized via `ffloor`): the environment reflection map.
  - `f6d0f03b` is a screen-space composite (`tex` 2D at `in.xy · w / w`, implicit LOD).
- `6p` also writes the pipeline's colour formats and blend state into the dump. `dfada20d` writes
  `A8B8G8R8_UNORM` (8-bit alpha, so the RGBM multiplier isn't starved of precision); `f6d0f03b` writes `R8_UNORM`.
  Neither blends.
- Marked one at a time (`shots/mk8d-specular-split.png`):
  - `dfada20d` (environment map) magenta: all shine gone, so it's the reflected light.
  - `f6d0f03b` alone: the kart turns almost fully white specular, so its R8 output is a per-pixel reflection
    mask (1 = full shine).
  PanVK's overbright reflections mean this mask comes out higher than on stock. The shader is only a screen-space
  copy (one implicit-LOD 2D sample at `in.xy · w / w`), so the error is in the texture it reads (whatever pass
  produces it, and that texture's format on PanVK) or in the mip selected for that sample.
- `6q` `debug.mesa.panvk.rp4.fsmark.mode=2` turns the listed shaders' implicit-LOD samples into LOD 0. Applied
  to `f6d0f03b`: no change (`shots/mk8d-specular-lod0.png`: PanVK | LOD 0 | stock), so mip selection is ruled
  out. The overbright mask comes from the *content* of the texture `f6d0f03b` reads.
- All 942 fragment shaders dumped (`6r`; `6p` kept a pointer that could go stale, so `6r` copies the state).
  Target formats: 465 write RGBA16F (97, the HDR scene), 324 B10G11R11 (122), 8 single-channel. `6738e096` writes
  R8 = dot(scene rgb, weights), a luminance downsample for bloom/glare. So `f6d0f03b` (an R8 copy) is a step in
  the bloom chain: forcing it to 1 blows the kart out white. The real difference sits upstream, in how bright
  the HDR reflections are.
- `6s` mode 2 also sets explicit LODs to 0. Applied to the environment-map encoder `dfada20d` (cube `txl` at a
  UBO-given LOD): the kart's shine drops sharply, below stock (`shots/mk8d-envmap-lod0.png`: PanVK | env map LOD 0
  | stock). Mip 0 of a light probe is expected to look darker than a blurred mip, so this alone doesn't prove
  anything. But PanVK at the game's own LOD is brighter than stock, which points at **the cubemap's lower mip
  levels holding too-bright data on PanVK**. They're generated at runtime, either by the game's downsample draws
  into cube-face mips or by 2D-engine blits (Eden `BlitImage` → `vkCmdBlitImage` on PanVK).
- Next step: find how those mips are produced (Eden `debug.eden.copylog` / blit logging around the cubemap) and
  test PanVK's cube-face/mip render and blit paths for that format.
- **Narrowed to mip 5 of the environment cubemap (2026-12-11, PanVK `6t`–`6w`):**
  - `6t`: the image log (`debug.mesa.panvk.image.log=1`) also lists cube-compatible images. The reflection map that
    materials sample is a BC3 128×128 cube with 8 mips, kept LINEAR because PanVK makes every compressed image with
    `BLOCK_TEXEL_VIEW_COMPATIBLE` linear. MK8D builds it on the GPU every frame: shader `f5cad52b` encodes an HDR
    cube into BC3 blocks (an RGBA32UI target), and Eden copies those blocks into each mip.
  - `6u` `debug.mesa.panvk.rp4.fsmark.mode=3/4` + `.fsmark.lodmax=N` clamps (3) or forces (4) the cube LOD in the
    listed shaders. Applied to `dfada20d` (`shots/mk8d-cl3-4-intro5.png` etc.):

    | `dfada20d` cube LOD | kart shine |
    |---|---|
    | game's own | overbright (as before) |
    | clamped ≤ 2, ≤ 4 | normal |
    | clamped ≤ 6 | overbright |
    | forced 5 | overbright, kart blown white |
    | forced 6, forced 7 | normal |

    So the bad data is in **mip 5 (4×4 per face)**. Mips 6 and 7 are fine.
  - `6v`/`6w` log, for every cube image, its layout, views and copies (`rp4 bccube …`). The BC3 cube's linear
    layout is correct (mip 5–7 = one 16-byte block per face, 64-byte rows). Its source is an RGBA16F 128×128 cube
    with 8 mips. The game renders mips 1–4 in place, but Eden keeps **mips 5–7 in separate small images** and
    copies them out of and back into the cube every frame (`cube L5 → tmp 4×4`, `tmp → cube L5`, same for L6/L7).
  - `PANVK_DEBUG=linear` (every image linear) and `PANVK_DEBUG=sync` (wait after every submit) both leave the
    shine unchanged (`shots/mk8d-dbg-linear-intro5.png`, `shots/mk8d-dbg-sync-intro5.png`). So it isn't a
    tiled-layout copy bug for small mips or a missing barrier: the 4×4 mip's *content* is too bright. Either the
    game's draw into that separately held 4×4 image renders differently on PanVK, or Eden's sync of the split mips
    hands back the wrong data.
  - Parked here: a cosmetic difference in one game, and the remaining suspects are in Eden's texture cache (why
    mips ≥ 5 get split off) and the mip-5 downsample draw. All diagnostics are off by default.
- Unrelated, seen once during a slow dump boot: an Eden crash in the motion-sensor path
  (`EmulationActivity.onSensorChanged` → `VirtualGamepad::SetMotionState` → `NPad::ControllerUpdate`, SIGSEGV at
  0x188), a sensor event arriving before HID is ready. Worth a guard in the Eden fork.

## Tears of the Kingdom (new, 2026-12-10 night)
Owner's 7z from `~/Downloads`: a 32 GB untrimmed XCI. Trimmed to the header's valid-data end (16.3 GiB, the removed 14.4 GB
tail verified all 0xFF), plus update v1.4.3; md5 matches on the laptop and the device. To make room, the PS1 folder (257
files, 18.4 GB) went to `~/Developer/rp4-roms-backup/PS1` (md5-verified) and was removed from the SD card (owner's choice).
Bench `harness/run_totk_bench.sh`: boot, A through the title screen (Continue), 20 s walking in the opening cave. 30 fps
game. Eden RP4 np33, PanVK `5m`:

| per-game config | fps (p50 33.3 ms in all) | GPU |
|---|---|---|
| none (global) | 25.36 / 25.19 / 26.29 | 67–74 % |
| `rp4_ubo_stream` | 27.25 | 71 % |
| **`rp4_ubo_stream` + `rp4_wfi_noevent` + `rp4_cubo_stream`** | **28.87 / 28.78 / 29.27** | 70–75 % |
| same + `rp4_lazy_clear` | 28.95 (p99 50 ms) | 70 % |

Kept the three-setting config (`configs/per-game-rp4/0100F2C0115B6000.ini`); clear-on-begin adds nothing measurable and
froze LA, so it stays off. Rendering correct (`shots/totk-5m-ubo3-end.png`). The shader cache was still warming up
during these runs.

**Warm-cache soak (2026-12-11):** `SECS=60 WALK=10` with the committed ubo3 config: **29.7 fps**, frame time p50 33.32 ms, p99 66.6 ms, GPU 70.7 %. The 28.8–29.3 short runs were shader-cache warm-up; once warm the game holds its 30 fps cap apart from rare single-frame hitches. Counted as ✅.

## LEGO Horizon Adventures (2026-12-10 night)
Boots since the keys update. The game ignores the harness's 0.2 s presses on its menus; ~1 s holds work
(`harness/run_lego_bench.sh`: consent → title → save slot → prologue, 20 s walking). 30 fps on Switch. Eden RP4 np33:

| config | fps (p50 33.3 ms) | GPU |
|---|---|---|
| global `5m` | 25.39 / 25.67 (first walk 25.12 / 26.20) | 77 % |
| **per-game `rp4_ubo_stream` + `rp4_wfi_noevent` + `rp4_cubo_stream`** | **26.46 / 27.24** | 80 % |
| same + driver `6e-afbc-sc10` | 27.72, **frame blown out pink/white** (`shots/lego-ubo3-6e-afbc-sc10-end.png`) | 78 % |
| same + driver `6i` | 24.59 | 80 % |

Kept the three-setting config on `5m` (`configs/per-game-rp4/010073C01AF34000.ini`). GPU-bound at ~80 % load. The
blow-out on `6e-afbc-sc10` looks like MK8D's glare on `5m`. Possible common cause: float render targets (AFBC
in 6e, something else in 5m). Next lead for both.

**Follow-up (2026-12-11):**
- 60 s warm-cache soak with the committed config: **27.43** (p50 33.32 ms, p99 50 ms, GPU 79 % at a steady 836 MHz).
  Frame times: 1384 two-vsync, 349 three-vsync, 29 one-vsync. Unlike TotK, warm-up isn't the gap.
- GPU atom trace (`debug.mesa.panvk.rp4.atrace`, driver `6k`, 3 s, raw trace kept locally, not committed): the fragment slot was
  busy only 1403 ms of 2952. It waited 1228 ms on dependency chains (vertex/tiler ← compute ← compute ← CPU), so
  it isn't a plain throughput limit. `tools/atrace/stacks.py` blames:
  - Eden's query-result copies (`QueryCacheRuntime::SyncValues` → `CopyBuffer`): 495 ms
  - texture-cache `CopyImage`: 243 ms
  - buffer-cache copies: 218 ms
  - `BeginRenderPass`: 152 ms
- Eden switches aimed at those waits, 40 s runs:

| config (on top of ubo3) | fps |
|---|---|
| base (repeat pair) | 27.67 / 26.86 |
| `rp4_wfi_noquery` + `rp4_query_nopost` | 27.62 |
| + `rp4_drawcopy` | 28.42, repeats 27.22 / 27.61 |
| + `rp4_skip_query_sync` | 27.98 |
| + `rp4_query_nopre` | 27.84 |

  All within run-to-run noise (~±0.5), so none were adopted. The dependency waits move rather than disappear:
  removing the query syncs leaves GPU load higher (82–84 %) at the same fps. LEGO stays at ~27 of 30.
- **Driver `6g16`** (16 tiler heaps, +1.5–2 fps on LA), per-game, alternating with the live config (global `5m`), 20 s
  prologue walk: base **26.66 / 26.27** (GPU 76–79 %) vs `6g16` **25.00 / 24.90** (GPU 81–82 %). Worse, like `6i`
  (24.59): the `6g`+ drivers cost LEGO ~1.5 fps. Stays on `5m` (2026-12-11).

## Link's Awakening: flashing re-check on the current build (2026-12-11)
Fresh check of the owner's flashing and artifact report on the build the device runs now (Eden RP4 np33,
per-game PanVK `6g-afbc-sc10-h16`, async GPU emulation off, all debug props cleared). Mabe Village walk,
screen-recorded (`REC=1 harness/run_la_bench.sh la-np33-flashcheck`): **54.83 fps while recording** (p50 16.66 ms,
GPU 89 %). `tools/flashcount.py`: **0 flashes in 1375 frames**. `tools/magenta.py`: **0 frames with
magenta/blue artifact blocks**. A contact sheet of 6 frames spread over the clip shows correct rendering
(tilt-shift blur, water, shadows). Flashing and artifacting stay fixed.

## PanVK `6l` (upstream G77 fixes): game checks (2026-12-11)
- MK8D: sparkle unchanged (`shots/mk8d-6l-intro5.png`).
- Metroid Prime Remastered: an A/B against `6i` was **invalid**. The title menu now defaults to the owner's own save
  (Tallon IV Landing Site), so `run_mpr_ball.sh` loaded it and its Start press opened the map. The "60 fps" runs
  were the map screen; the files were moved out of the repo. Skipping Start reached gameplay (60.0, GPU 63 %), but
  the stick input didn't move Samus, so it isn't a morph-ball bench either. The frigate scene now needs a new game
  in a free slot, which risks the owner's save, so it wasn't done. The MPR saves are backed up on the laptop
  (`~/Developer/rp4-save-backups/mpr-2026-12-11`). MPR stays on `6i`; `6l` is built and on the device, but no
  game uses it yet.
- Link's Awakening, Mabe Village walk, Eden RP4 np34. `6l` was given the same settings as LA's driver via props
  (`afbc.storage=1`, `rp4.skipcache=10`, `rp4.heaps=16`), alternating with LA's `6g-afbc-sc10-h16`:
  `6l` 57.19 / 56.40 / 56.56 vs `6g` 56.71 / 57.19 / 56.78 (GPU ~91 % at 836 MHz). No difference; the upstream
  `fpow` rewrite and the correctness fixes don't move LA. LA stays on `6g-afbc-sc10-h16`.

## BotW updates 1.6.0 / 1.9.0: installed, but render corrupt on this device (2026-12-11)

**Discovery:** the Eden RP4 app never applied BotW's update or DLC. Its only game folder is the SD card's
`Games/roms/switch` (deep scan). The internal `/sdcard/Games/switch/updates` folder that held update 1.6.0 isn't
scanned. Every earlier BotW number (20 of 30) is the **base game v1.0.0**. (The base game itself stays on internal
storage and is launched by URI.)

**Install:** the owner's 1.9.0 update (`v1114112`, md5 matches the laptop copy) is now in the SD card's
`updates/` folder. Eden applies it (`RomFS: Update (v0.17.0) applied`; ExeFS from the update). The old 1.6.0 file
was moved to `/sdcard/Games/switch-old-updates/`. An SD copy of it and DLC 1 are in `/storage/2C32-CEEB/Games/parked/`
(not scanned).

**Problem:** with any update applied, the world renders as noise. Link, floor and walls are covered in colored
~16 px screen-aligned blocks. Fog and lighting look right. With 1.9.0, Shrine of Resurrection walk, fps / screenshot:

| run | fps | picture |
|---|---|---|
| 1.9.0, live config (np35 + `5m` + `rp4_ubo_stream`) | 22.73 | colored blocks |
| 1.9.0, no `rp4_ubo_stream` | 14.71 | colored blocks |
| 1.9.0, stock Mali driver (pin-2) | 18.81 | finer corruption |
| 1.9.0, GPU accuracy High + DMA accuracy Safe | 22.7 | colored blocks |
| 1.6.0 (`v786432`), live config | 21.44 | colored blocks |
| 1.6.0 without DLC | 21.42 | colored blocks |
| 1.6.0, official Eden app v0.2.1 + `5m` | 16.09 | colored blocks |
| 1.6.0, **official Eden app v0.2.1 + stock Mali driver** (no rp4 changes at all) | 13.39 | **fine grain/speckle**, no colored blocks |
| 1.6.0, PanVK `PANVK_DEBUG=noafbc` | 18.98 | fine grain/speckle, no colored blocks |
| base v1.0.0 (update disabled) | 20.14 | clean |

**Ruled out:**
- *Bad files.* An on-device SHA-256 of every NCA matches its content ID: the base program NCA and both updates' NCAs.
  Only two small metadata NCAs in the base (264 KB and 1.2 MB, control/legal) differ.
- *Eden's base+update merge (BKTR).* A hactool built for Android (`/work/hactool-arm`, patched to read an NCA
  inside an NSP by `path@offset@size`; keys never left the device and were deleted afterwards) verifies the merged
  1.6.0 RomFS: superblock and all IVFC levels 0–5 GOOD over the whole 15 GB. A debug hook in Eden
  (`debug.eden.romfs_dump`) copies six files out of Eden's own patched RomFS: four from the base and two from the
  update, texture archives and packs. All are byte-identical to hactool's extraction.
- *Texture data.* With `debug.eden.dmastat`, the first 3000 texture uploads are checksummed. The 575 BC1 uploads are
  identical between v1.0.0 and v1.6.0. BC1 is native on this GPU (no CPU decode). The fork's BCn→ETC2 transcode is
  off here.
- *DMA engine.* It isn't used at all in this scene.
- *CPU emulation.* Dynarmic instead of NCE, and CPU accuracy Accurate: same corruption.
- *Shader cache.* A fresh one gives the same corruption.
- *Async GPU.* Turning it off gives the same corruption.

**Mixing versions** crashes at boot: v1.6.0 code with v1.0.0 data, and v1.0.0 code with v1.6.0 data.

**What differs:** `debug.eden.viewlog` shows 1.6.0 reusing render target memory under another format. It creates
views RGBA8 ↔ R11G11B10F at 1280×720 / 640×360 / 576×324 / 512×288, RGBA8 → A2B10G10R10 at 1280×720, and
R16F → RG8. v1.0.0 makes none. On PanVK these images are AFBC (v9+ allows AFBC with MUTABLE_FORMAT), so a different
AFBC layout reads back as noise. That matches the colored blocks going away with `noafbc`.

Forcing Eden to make a new image instead of a view (`debug.eden.broken_views=1` / per-game `rp4_strict_views`, np42/43)
removes all reinterpreting views. One 1.6.0 run looked clean, but the repeat and 1.9.0 were corrupt again, so the
corruption varies from run to run. The remaining fine grain also appears on the official app with the stock Mali
driver. So that part is an upstream Eden-on-Mali problem with BotW 1.6+, not something in this tuning.

**Left on the device:** 1.9.0 is installed on the SD card but **disabled in Eden RP4** (Add-ons, `Update` for
01007EF00011E000). BotW boots clean as v1.0.0 (20.14 fps, `botw-final`). Turn the update back on in the game's
Add-ons screen to see the corruption. Eden RP4 is back to np35. The np38–np43 diagnostic builds are in
`~/Developer/eden-rp4-apks/`. Their switches are default off, apart from np39's DMA guard, which has been reverted
in the source.

## Updates in the internal folder now apply (2026-12-11, evening)
The internal `/sdcard/Games/switch` folder (with its `updates/`) is added to Eden RP4 as a second deep-scanned game
folder (`Paths\gamedirs\2`; the app already held a persisted read grant for it). Until now, none of the updates there
were applied in either Eden app. BotW's internal DLC moved to `/sdcard/Games/switch-old-updates/`, since it needs an
update and BotW's update stays disabled. Re-checks on Eden RP4 np35 with the updated versions:

| game | update now applied | result |
|---|---|---|
| Hades | v589824 (0.9.0) | **60.02** (p99 16.68 ms), was 59.8 |
| Paper Mario TOK, castle (`run_pm_castle.sh`) | v65536 | **25.41 / 23.69 / 24.44** (Dynarmic), p50 33.3 ms, GPU ~62 % (was 18.9–23.3). NCE still hangs to black with the update |
| Cat Quest | v131072 | 59.97 |
| Octopath Traveler | v327680 | 29.99 (native 30) |
| Pokémon Let's Go Pikachu | v131072 | 29.99 (native 30) |
| Animal Crossing NH | v1835008 (2.0) | 29.95 (game cap); the first boot after the update exited to the launcher once, the second was fine |
| Super Mario Odyssey | v393216 (1.4.1) | 57.06 in the survey's opening cutscene (was 59.9 in the opening) |

**Harness fixes from these runs:**
- `title.sh` now checks that the booted game's `custom/<TID>.ini` was rewritten at launch. One run had Eden reopen the
  previous game (Animal Crossing benched as "Paper Mario"). On a mismatch it stops Eden and logs to
  `results/wrong-game.log`.
- Per-game ini gotcha: with `<key>\default=true` Eden ignores the stored value. So switching Paper Mario back to Dynarmic
  needs `cpu_backend\default=false` as well as `cpu_backend=0`; one "Dynarmic" run had really been NCE.
- Paper Mario castle with the update on PanVK `5m` instead of stock pin-4: **10.94** fps at GPU 97 % (p50 83 ms).
  PanVK is still far slower in this scene, so PM stays on stock pin-4 + Dynarmic.

## BotW update corruption solved; LA ~58–59 with deferred clears + present wait (2026-12-11, night)

Owner: "crank neon on links awakening and BotW to unstick yourself", with Fable as a second model. Neon's quota
was used up (resets ~2026-12-14), so two **Fable 5.2 (xhigh)** research agents took LA and BotW, sharing the
device through `harness/devlock.sh`. Both ran out of Fable quota mid-evening. Their full working notes, with traces,
counters and every run, are in `results/neon-botw-notes.md` and `results/neon-la-notes.md` (the `neon-` label is
from the brief). I merged both changes into **Eden RP4 np44** (`eden/README.md` item 39) and re-measured.

### BotW: one surface bound to two colour render targets (found by the BotW agent)
BotW's G-buffer pass binds the same image to colour slots 1+2 (albedo, RGBA8_SRGB) and 3+4 (normals/material,
RGBA8), with the second slot of each pair masked off (colour masks `F F 0 F 0 F`). On the Switch's
immediate-mode GPU the masked slot is a no-op. Eden made a Vulkan framebuffer with the same view in two
attachments. A tiler keeps a tile buffer per attachment and writes each back, so the masked slot's stale tiles
race with the real ones. Each 16×16 tile comes out new, stale, or torn (AFBC header from one write, payload from
the other). That one bug explains all the earlier symptoms: coloured blocks on PanVK, fine grain with `noafbc` or the
stock Mali driver, and run-to-run variation. **v1.0.0 had it too**: there the stale copy won almost everywhere, which
is the dark, hazy shrine with Link as a silhouette in every earlier BotW screenshot. The format-reinterpreting views
blamed earlier are valid Vulkan and not the cause. Evidence: per-render-target bind log, and GPU image dumps of
the two G-buffer images (checkerboard of valid/black/noise tiles; complete with the fix).

Fix (`eden/rp4_rt_alias.h`, on by default, `debug.eden.rtalias=0` = off): when two colour slots hold the same
surface and one is masked off, that slot isn't attached and its pipeline format is NONE. Upstream Eden has the
same bug (official app + stock driver shows the grain).

| BotW, Shrine of Resurrection walk | fps | p50 ms | GPU | picture |
|---|---|---|---|---|
| agent build `nb3`, 1.9.0, fix on (×2 boots) | 23.10 / 22.92 | 50.0 | 78–80 % | correct |
| agent build `nb3`, v1.0.0, fix on | 20.09 | 50.0 | 78 % | correct (no more dark silhouette) |
| agent build `nb3`, 1.9.0, same APK, `rtalias=0` | 22.64 | 50.0 | 81 % | coloured blocks |
| **np44, 1.9.0** (×2) | 22.97 / 22.95 | 50.0 | 77–78 % | correct (`shots/b44-190-1-end.png`) |
| **np44, 1.9.0 + present wait** (×2) | **24.00 / 23.76** | 33.3 / 50.0 | 82 % | correct (`shots/b44-190-pw-2-end.png`) |

**Update 1.9.0 is now enabled** (Eden add-ons; `harness/botw_update.py on|off|show`). BotW's per-game config gets
`rp4_present_wait`. Still short of 30: with the fix, Eden's GPU thread needs ~29.5 ms per frame and then waits
~15 ms for the host GPU (~44 ms per frame of GPU work: 163 render passes per frame, the G-buffer pass split 6–8 times by
fragment barriers and Eden's every-512-draws flush, 12.4 ms of it). The game also drops to 1024×576 dynamic
resolution in about half the frames. Holding the 512-draw flush back to the next barrier (`lazy_flush`) was worse
(19.6): the GPU starves.

### Link's Awakening: deferred clears and present wait (found by the LA agent)
- **Clear-only passes.** The game clears every target at the top of the frame, before binding colour and depth
  together, so 9 of ~49 passes per frame only clear one attachment, and the pass that draws later reloads it.
  `rp4_defer_clear` remembers a full clear and makes it the next pass's `LOAD_OP_CLEAR` (or an image clear if
  the target is used another way first): 13 clears/frame → 8.5 taken as load-op clears, 1.5 written out, 0 mismatches.
  Fragment jobs 147 → 112 per frame, tiles 118 k → 97 k, fragment slot 14.1 → 13.3 ms per frame (Mali counters).
- **Frames never overlapped on the GPU.** `Swapchain::Present` holds `scheduler.submit_mutex` around
  `vkQueuePresentKHR`. PanVK on a kbase job-manager GPU can't export a fence for unfinished work, so present blocks
  until the frame has finished on the GPU, and no submit of the next frame gets through meanwhile (trace: every
  frame's `vkQueueSubmit` starts 3–9 µs after `QueuePresent` returns, which took 17.6–18.5 ms). The fragment slot
  idled ~1.2 ms at every frame start. `rp4_present_wait` waits for the frame's fence on the present thread
  *outside* the mutex first, so the following present returns at once. This should apply to every game on PanVK.

np44, Mabe Village walk, alternating (one session):

| run | 1 | 2 |
|---|---|---|
| neither | 56.47 | 54.34 |
| `defer_clear` | 57.91 | 57.36 |
| `present_wait` | 58.51 | 58.17 |
| both | 58.20 | **59.44** (p99 16.9 ms) |

Adopted for LA: per-game `rp4_defer_clear` + `rp4_present_wait`. From the per-game config (no props): **58.20 / 59.15**.
BotW from its per-game config (1.9.0, present wait): 24.30, rendering correct. Recorded LA run with both:
57.78 fps while recording (vs 53–55 recorded before), **0 flashes in 1442 frames, 0 artifact frames**
(`tools/flashcount.py`, `tools/magenta.py`).

Also checked and dropped (LA agent): earlier submits at guest wait-for-idle (`rp4_wfi_flush`, −1 to −2 fps,
the submits queued behind the same mutex); layered framebuffers and oversized render areas (not the case).

**New LA artifact found:** the Autosave slot's thumbnail on the file-select screen is colour noise with a black
lower half, on np35 as well. The game stores the 192×108 thumbnail in the save (`screenshot3.bin`, written
2026-12-10), so it was captured wrong when that autosave was made (a GPU→CPU readback of the frame). Not yet
investigated; save backed up to `~/Developer/rp4-save-backups/la-2026-12-11`.

**Harness:** `harness/pgcfg.py <TID> key=value` sets per-game keys (with `default=false`).
`harness/title.sh`'s wrong-game check is now opt-in (`WRONG_GAME_CHECK=1`). Eden doesn't rewrite the per-game ini on
every start, so a config edited minutes earlier made it stop the right game (4 aborted runs tonight).

### Present wait on the other games (np44, `debug.eden.present_wait=1` vs off, one session)
Frame intervals counted in vsyncs (1 = 16.7 ms) from the bench JSONs:

| game | off | present wait | pacing |
|---|---|---|---|
| LA (above) | 56.47 (1 % low 30.0) | 59.44 (1 % low **59.16**) | smoother: 1843 × 1 vsync, 18 × 2 |
| BotW 1.9.0 | 22.97 / 22.95 | 24.00 / 23.76 / 24.30 | slightly wider (a few 1- and 5-vsync frames) |
| LEGO prologue | 27.46 / 26.99 | 29.48 / 28.84 | **worse**: off = 2–3 vsyncs; with it 1 vsync ×388, 4–8 vsyncs ×126 (1 % low 20 → 9–10). Stutters, not adopted |
| MK8D race, 3 windows | 27.30 / 26.61 / 45.66 | 30.45 / 28.47 / 38.67 | mixed, MK8D runs are noisy; needs more runs |
| Paper Mario castle (stock driver) | 24.87 | 25.41 | ~same (the stock driver exports real fences) |
| Hades | 59.77 | 59.83 | at vsync either way |
| SMB Wonder | 59.92 | 59.92 | at vsync either way |

Present wait stays per-game: LA and BotW only. In LEGO, frames that overlap on the GPU then reach the display
back to back, and the game's 2-vsync pacing breaks.

## MK8D overbright white shine: fixed (Eden RP4 np45, 2026-12-11 night)
Owner: the white values look blown out, too many pure whites, "really bright in certain areas when it probably should
be more gradient". Earlier work had narrowed it to the low mips of the BC3 reflection cube (see the MK8D section).

- Hint from BotW (stale tiles written back): np44 with the render-target alias fix still shows the shine
  (`shots/mk8d-np44-intro6.png`).
- `debug.eden.dumpcube` dumped the cube mid-race. The BC3 128×128 cube array (8 cubes, 8 mips) holds blocks whose
  32-bit words are almost all `00000000` or `FFFFFFFF` (decoded: white RGB, alpha 0 or 1). `debug.eden.bclog` showed how
  the game builds it: one RGBA32UI render target per mip (32×32, 16×16, 8×8, 4×4, 4×2, 4×1 ×3 texels = BC3 blocks,
  padded to the 64-byte GOB width) that its encoder shader writes raw BC3 blocks into, then a copy into the cube.
  The RGBA32UI targets themselves were 95–99 % `0`/`FFFFFFFF` words at every size, so the encoder's output was
  already lost when written.
- Cause: Eden's SPIR-V declares every fragment output as `float` except on MoltenVK (`vk_pipeline_cache.cpp`,
  `color_output_types`). The encoder's integer bits are bit-cast to float and written to a UINT attachment, which
  Vulkan leaves undefined. PanVK's blend unit converts float → uint numerically, so a bit pattern that
  reads as a large float saturates to `FFFFFFFF`, and a small or negative one to 0.
- Fix (np45): typed integer outputs on PanVK as well. The [np44 capture](shots/mk8d-np44-intro6.png)
  shows broad white glare on the kart and cap. [np45](shots/mk8d-np45-intro6.png) preserves their shading.
  [The stock capture](shots/mk8d-stock-intro5.png) still has a smaller bright patch. See the
  [archived image comparison](#integer-output-checks-in-mario-kart-and-links-awakening-2026-12-13).
  The fix applies to every game that renders to an integer target on PanVK.
- Regression check on np45 (one run each, per-game configs): LA 59.14, BotW 1.9.0 24.11, MK8D 34.06 (race window 3,
  noisy as always), LEGO 27.70, SMB Wonder 59.92, Hades 59.80, TotK 29.26, Kirby 29.96. Every game renders
  correctly (end-of-bench screenshots checked).

### LA Autosave thumbnail: fixed by np45's integer outputs
LA's file-select screen showed the Autosave slot's thumbnail as colour noise with a black lower half. The game
stores the 192×108 thumbnail in the save (`screenshot<slot>.bin`). Saving through the in-game System → Save menu
into the empty File 2 / File 3 slots, same spot in Mabe Village:

| build | stored thumbnail |
|---|---|
| np35 (before tonight) | noise, black lower half (`shots/la-thumb5-menu.png`) |
| np45 | correct village picture (`shots/la-thumb4-menu.png`) |
| np45 with `debug.eden.int_outputs=0` | noise again (`shots/la-thumb6-menu.png`) |

So it was the same bug as MK8D's shine: the game packs the thumbnail through an integer render target. The live
preview in the save dialog was right in every case; only the stored copy was broken. Clean-up: the test saves
in File 2/3 were deleted again, and the Autosave's stored thumbnail was replaced with the good np45 one from the
same spot (`shots/la-thumb7-menu.png`). Its save data is untouched. Backups: `~/Developer/rp4-save-backups/la-2026-12-11`
(original) and `la-2026-12-11-tests`.

### MK8D: repeatable bench, and `fast_gpu_time` High → 60 fps (2026-12-12)
**Bench.** `harness/run_mk8d_ghost.sh`: Time Trials → Mario Kart Stadium → View Ghost (staff ghost "Nin*Chris"), a
replay with no AI and no input, benched 3 × 30 s from ~14 s in. Menu rows are found by colour
(`harness/menu_row.py`; MK8D remembers menu positions and the cursor wraps). The first repeat runs failed because boot
time varies (Eden first builds ~2,700 cached shaders, longer if the screen sleeps), so the script now presses L+R until
the main menu shows twice in a row. `menu_row.py` needs a score > 70 that beats the next row by 40, because the title
screen's fireworks scored 60–71 on one row. The Grand Prix bench (`run_mk8d_race.sh`) swings 27–52 between runs, too
much to judge ±10 % changes.

**`[Renderer] fast_gpu_time`** (Normal 0 / Medium 1 / High 2; Eden divides the GPU tick counter the game reads by
256 × value). MK8D picks 60 or 30 fps from the GPU time it measures. Ghost replay, alternating runs, global setting:

| fast_gpu_time | runs (fps per 30 s window) | GPU load |
|---|---|---|
| 0 (global default here) | 41.18 / 39.09 / 29.72; 32.67 / 37.86 / 30.48; 46.33 / 36.08 / 29.93; 40.14 / 29.46 / 29.60 | 57–68 % |
| 2 | 59.33 / 59.41 / 59.09; 58.96 / 59.26 / 59.16; 58.31 / 59.86 / 58.62 | 64–69 % |
| 2, per-game ini (global 0) | 59.86 / 59.48 / 59.02 | 65–69 % |

The host GPU load is the same, so the 30 fps stretches were the game's choice, not a host limit. Grand Prix (Mushroom
Cup race 1, 12 karts) with the per-game setting: **51.98 / 47.03 / 48.78 and 51.47 / 46.95 / 50.12** (1 % low 30,
GPU 58–63 %), against 27–52 before. Frame times are 16.66 ms with stretches at 33.3 ms, so the race still drops
frames on busy stretches. Medium (÷256) and High (÷512) both make the measured GPU time near zero, so going further
won't help. Intro and race screenshots render correctly (`shots/mk8d-pg2-intro*.png`).

**Adopted:** `configs/per-game-rp4/0100152000022000.ini` sets `fast_gpu_time=2` (MK8D only; it lowered Kirby and
Paper Mario on 2026-12-08, so the global value stays 0). The Medium run (`g1`) and one High run failed in the menus
before the bench fix, so Medium is untested here.

**Grand Prix A/B on top of it** (per-game `fast_gpu_time=2`, alternating, 3 × 30 s; r1 of base1/pw1 was still in
the countdown at GPU 44 % and is left out):

| variant | round 1 | round 2 |
|---|---|---|
| base (PanVK `5m`) | – / 50.60 / 45.08 | 51.75 / 46.28 / 47.89 |
| `debug.eden.present_wait=1` | – / 51.94 / 46.96 | 52.04 / 45.70 / 49.09 |
| PanVK `6z4` (per-game driver) | 41.50 / 49.73 / 45.86 | 50.68 / 43.64 / 47.71 |

All within noise (~44–52). Neither is adopted.

## BotW 1.9.0 runs natively (NCE); submit interval (np46) doesn't help (2026-12-12)
**NCE.** The owner heard that BotW from 1.6 on supports NCE. Confirmed on the device: an in-process profile of the
guest cores (`debug.mesa.panvk.prof=CPUCore`, 12 s during the walk, `results/prof-botw-190-np46-symbolized.txt`) shows
`Core::ArmNce::RunThread`, ~71 % of samples in guest code run straight from `memfd:HostMemory`, and no Dynarmic
frames. The updates switch the program to the 39-bit address space, so Eden's NCE accepts it, and its log has no
"Program does not utilize 39-bit address space" warning. The 2026-12-10 NCE failures (36-bit layout) were all v1.0.0,
because the RP4 app wasn't applying updates then. Each guest core thread got ~600 samples of a possible ~3,000, so
it is ~20 % busy. The CPU is not the limit; the host GPU is (83–85 % load, ~44 ms of GPU work per frame).

**`debug.eden.flush_draws=N` (Eden RP4 np46)** submits every N draws instead of Android's 512. Each submit ends the
render pass, and BotW's 2,900-draw G-buffer pass was split 3–5 times per frame by it. `run_botw_bench.sh`,
alternating:

| N | fps | p50 ms | GPU |
|---|---|---|---|
| 512 (default) | 24.07 / 24.15 | 33.33 | 85.4 % |
| 1024 | 24.07 / 24.18 | 33.33 | 83.1–83.5 % |
| 1536 | 23.55 | 49.97 | 79.9 % |
| 2048 | 22.83 / 23.08 | 49.98 | 82.2–82.4 % |

Fewer splits save store/reload bandwidth, but the GPU then waits longer for each batch: the same trade-off as the
Fable agent's `lazy_flush` (19.61). Default kept; the prop stays as a diagnostic.

## BotW 1.9.0: render-pass knobs from LA/SMBW, 24 → ~28.3 (2026-12-12)
BotW became host-GPU-bound with the np44 fix and NCE. Its frame trace showed 163 render passes per frame and ~100 M
attachment pixels loaded at pass starts. None of the render-pass switches built for LA/SMBW had been tried on BotW
while it was CPU-bound. Eden RP4 np46, PanVK `5m`, per-game config (`rp4_ubo_stream`, `rp4_present_wait`), switches set
as props, `run_botw_bench.sh`, two alternating rounds:

| added on top of the row above | round c | round d | p99 ms |
|---|---|---|---|
| base | 24.23 | 24.05 | 67 / 83 |
| `lazy_fb` + `lazy_wfi` (keep the pass open across fragment barriers / WFI) | 25.25 | 24.82 | 67 / 83 |
| `lazy_clear` + `defer_clear` | 26.34 | 25.90 | 67 |
| `lazy_dontcare` | 25.81 | 25.57 | 67 |
| `wfi_noevent` + `wfi_noquery` | **28.50** | **28.10** | 67 |

An earlier pair: `lazy_fb` alone 24.17 / 24.00 (no change), `lazy_fb` + `lazy_wfi` 25.09 / 24.92 vs 24.03 / 24.30.
Screenshots (`shots/botw-np46-WCDN-c-*.png` vs `base-c`) are the same. `lazy_dontcare` looks slightly negative here.

**On the per-game config** (the knobs above as `rp4_lazy_wfi`, `rp4_lazy_clear`, `rp4_defer_clear`, `rp4_wfi_noevent`,
`rp4_wfi_noquery`; `lazy_fb` and `lazy_dontcare` left out), alternating:

| variant | round a | round b |
|---|---|---|
| config | 28.49 | 28.25 |
| + `debug.eden.lazy_fb=1` | 28.68 | 28.45 |
| + `debug.eden.lazy_dontcare=1` | 28.06 | 28.22 |
| + PanVK `6g-afbc-sc10-h16` (LA's driver: AFBC on storage-flagged targets, fewer cache flushes) | **29.54** | **29.09** |
| + `rp4_cubo_stream` | 28.52 | 28.75 |

**Adopted:** BotW's per-game config now has those five switches and driver `6g-afbc-sc10-h16`: **~29.3 of 30**
(24.0–24.3 this morning). p99 67 ms; the AFBC screenshots are clean (`shots/botw-np46-afbc-a-end.png`, counter 30.0).
Only the Shrine of Resurrection walk is benched; the outdoor Great Plateau is next.

### Same recipe on LEGO Horizon (2026-12-12)
Eden RP4 np46, LEGO's config (`rp4_ubo_stream`, `rp4_wfi_noevent`, `rp4_cubo_stream`, PanVK `5m`), prologue walk
(`run_lego_bench.sh`), alternating. "Switches" = `rp4_lazy_wfi` + `rp4_lazy_clear` + `rp4_defer_clear` + `rp4_wfi_noquery`.

| variant | runs (fps) |
|---|---|
| config | 27.57, 27.38 |
| + switches | 27.75, 27.46, 28.00, 28.29 |
| + PanVK `6g-afbc-sc10-h16` | 28.18, 28.77, **picture blown out** |
| + both | 29.56, 28.89, **picture blown out** |
| + both, `debug.mesa.panvk.afbc.storage=0` (AFBC hack off, skipcache kept) | 26.48, 27.63 |

The speed-up comes from AFBC on storage-flagged render targets, and LEGO really does use one of them as a storage
image (bloom whites everywhere, `shots/lego-np46-both-a-end.png`). np45's integer outputs don't change that. **Adopted:**
the switches (~27.9 avg, +0.4, picture correct). LEGO stays ~28 of 30. Reaching 30 would take AFBC that stays correct
under storage access (an AFBC↔linear resolve, or AFBC only on targets never bound as storage), which needs more work.

### Same switches on Paper Mario's castle (2026-12-12)
Eden RP4 np46, PM's config (stock Mali `pin-4`, `rp4_wfi_noevent`), castle courtyard (`run_pm_castle.sh`), alternating:

| variant | round a | round b | p99 ms |
|---|---|---|---|
| config | 24.79 | 25.06 | 217 / 200 |
| + `rp4_lazy_wfi` `rp4_lazy_clear` `rp4_defer_clear` `rp4_wfi_noquery` | **28.43** | **28.84** | 100 / 83 |

The Eden-side switches work on the stock driver too. The worst stutters also halve. Screenshots match
(`shots/pm-np46-knobs-a-castle-*.png`). **Adopted** per-game: PM castle ~28.6 of 30 (was ~25).

### Same switches on MK8D Grand Prix (2026-12-12)
Per-game `fast_gpu_time=2`, race 3 × 30 s, alternating; the switches are `rp4_lazy_wfi`, `rp4_lazy_clear`,
`rp4_defer_clear`, `rp4_wfi_noquery`, `rp4_wfi_noevent`:

| variant | round a | round b | GPU |
|---|---|---|---|
| config | 44.65 / 48.55 / 44.48 | 51.97 / 46.28 / 48.78 | 56–64 % |
| + switches | 51.32 / 50.94 / 49.95 | 52.53 / 49.12 / 51.91 | 50–55 % |

Mean 47.5 → 51.0 at lower GPU load. The race renders correctly (`shots/mkgp-np46-knobs-b-end.png`). **Adopted** per-game.

MK8D with PanVK `6g-afbc-sc10-h16` on top (switches in config): config 52.70 / 48.29 / 51.17 and 52.86 / 51.31 / 51.94;
AFBC driver 47.60 / 53.31 / 52.55 and 52.19 / 50.16 / 52.06. Same (~51.4), not adopted. GPU load is now only 46–55 %, so
the remaining Grand Prix drops to 33 ms frames aren't host-GPU time.

### Same switches on Tears of the Kingdom (2026-12-12)
Opening cave climb (`run_totk_bench.sh`), config (`rp4_ubo_stream`, `rp4_wfi_noevent`, `rp4_cubo_stream`):
config 28.99 / 29.44, + `rp4_lazy_wfi` `rp4_lazy_clear` `rp4_defer_clear` `rp4_wfi_noquery` **29.90 / 29.67**. Renders
correctly (`shots/totk-np46-knobs-b-end.png`). **Adopted** per-game.

**MK8D Grand Prix CPU profile** (np46, switches on, `debug.mesa.panvk.prof=CPUCore,GPU,VulkanWorker`, 20 s mid-race,
250 Hz, so 5,000 samples = one core fully busy; `results/prof-mk8d-gp-np46-symbolized.txt`):

| thread | samples | busy | where |
|---|---|---|---|
| CPUCore_0 | 3,135 | ~63 % | 73 % JIT code (v1.0.0 is AArch32 → Dynarmic), 2.6 % A32 decoder |
| CPUCore_1 / 2 | 2,456 / 1,898 | ~49 / 38 % | same mix |
| GPU (Eden command processor) | 2,176 | ~44 % | draws via the macro HLE (`GraphicsPipeline::Configure` 40 % inclusive), libc 21 % |
| VulkanWorker | 1,192 | ~24 % | PanVK 67 % |

No thread is saturated, and the GPU is ~50 % busy, so the 33 ms frames come from the chain between them, not from one
stage. The game is v1.0.0 (AArch32, JIT). Not pursued further today.

### Follow-ups on the adopted configs (2026-12-12, np46)
- **LA** + `rp4_lazy_wfi`: 58.22 / 57.57 (+ `lazy_fb` 57.98 / 57.78) vs config 58.71 / 58.74, GPU 88–95 %. Worse, not adopted.
- **PM castle** + `debug.eden.lazy_fb=1`: 28.59 / 28.54 vs 28.65 / 27.96. Noise. GPU ~58 %; PM runs on Dynarmic.
- **BotW** + `rp4_cubo_stream` + `lazy_fb`: 29.23 / 29.55 vs config 29.39 / 29.32. Noise; BotW's config holds at ~29.35.

### Paper Mario back on NCE (Eden RP4 np47, 2026-12-12)
PM had to run on Dynarmic since 2026-12-08: on NCE it went black after the opening dialogue (a guest-fault loop).
np47 ports the core of upstream Eden #4604 (`rp4_nce_gpuwrites`: emulate an access to a page with pending GPU writes
instead of invalidating and retrying). `run_pm_castle.sh` goes through that same opening dialogue. Alternating:

| CPU backend | round a | round b |
|---|---|---|
| Dynarmic (config until now) | 28.25 | 28.67 |
| NCE + `rp4_nce_gpuwrites` | 29.29 | 29.49 |
| NCE, plain | 29.33 | — |

Both NCE variants got through the opening into the castle, so the old loop no longer shows up on this route, with or
without the fix. **Adopted:** PM per-game `cpu_backend=1` (NCE) + `rp4_nce_gpuwrites=true`, kept as a safety net.
PM castle **~29.4 of 30**.

### LEGO: keep STORAGE only on its storage images (np47, 2026-12-12)
`debug.eden.storagelog=1` on the prologue walk: LEGO binds as storage images only 1280×15×5 volumes (fmt 0 / 12 / 21),
a 16×32×16 (fmt 3), and small fmt 16 images (1×1, 32×32, 256×64, 192×104). It never binds a 720p target that way.
`debug.eden.rt_nostorage=1` + `debug.eden.storage_keep=0:1280:15,21:1280:15,12:1280:15,3:16:32,16:0:0` (STORAGE dropped
from every other colour target, so they get normal AFBC):
- With PanVK `6g-afbc-sc10-h16` and `afbc.storage=0`: 28.98, but the **picture is broken** (black / washed out,
  `shots/lego-np47-rtns-a-*.png`).
- On `5m`: 27.73 / 28.06 (config 28.06 / 28.76). Second AFBC round 29.42, also broken.

Dropping STORAGE breaks LEGO, so some target it writes as storage goes through a path `storagelog` doesn't see, or a
format/view mismatch. Not adopted. LEGO stays ~28.

### Presentation mode on MK8D Grand Prix and LA (np47, 2026-12-12)
Both games now aim for 60. Under FIFO a frame that misses vblank by a little costs a whole extra 16.7 ms, so
presentation was re-tested (the 12-11 MK8D test predates `fast_gpu_time`, when the game chose 30 itself).
MK8D config (`fast_gpu_time=2` + switches), race 3 × 30 s, alternating:

| variant | round a | round b | mean |
|---|---|---|---|
| FIFO (config) | 45.63 / 52.93 / 50.72 | 51.91 / 49.82 / 52.17 | 50.5 |
| Mailbox (`use_vsync=1`) | 53.28 / 49.37 / 52.24 | 52.50 / 50.17 / 50.42 | 51.3 |
| `rp4_present_wait` | 52.30 / 50.94 / 51.90 | 52.50 / 51.60 / 52.47 | **52.0** |

**Adopted:** MK8D per-game `rp4_present_wait=true` (+1.4 mean; every window ≥ 50.9).
LA (config as is), Mabe walk: FIFO 59.48 / 59.36, Mailbox 59.15 (round b produced no bench output). No gain; LA stays FIFO at **~59.4**.

### MK8D Grand Prix: CPU accuracy Unsafe (np47, 2026-12-12)
MK8D v1.0.0 is AArch32, so it runs on Dynarmic, where Unsafe turns on np17's local exclusive monitor and fast dispatch.
Per-game `[Cpu] cpu_accuracy=2` against the config (Auto), race 3 × 30 s, alternating:

| variant | round a | round b | mean |
|---|---|---|---|
| config (Auto) | 53.79 / 48.48 / 52.36 | 52.43 / 50.82 / 53.35 | 51.9 |
| Unsafe | 52.75 / 52.09 / 52.77 | 53.29 / 53.12 / 51.55 | 52.6 |

+0.7, within run-to-run noise. The race renders correctly (`shots/mkgp-np47-uns-b-end.png`). Not adopted; MK8D keeps Auto.

<a id="mk8d-driving-windows"></a>

### Mario Kart Grand Prix at 720p, CPU settings and a timing correction (np47, 2026-12-12)

I recovered the last two alternating runs on Mario Kart Stadium. The test enabled
`use_optimized_vertex_buffers` and `skip_cpu_inner_invalidation` together. The saved configuration has both off.

| Settings | Race A, windows 1 / 2 / 3 | Race B, windows 1 / 2 / 3 |
|---|---|---|
| Saved (`cfg3`) | 52.74 / 49.52 / 52.22 | 52.16 / 48.83 / 53.57 |
| Both on (`ovb`) | 52.08 / 49.31 / 51.17 | 52.42 / 50.98 / 54.27* |

All four start screenshots show the confirmation prompt. In a repeat with the same script,
[the countdown](shots/mkgp-np47-probe1-hud4.png) was still running 31 seconds after that prompt.
This puts menus, loading and the flyover in window 1. The last starred window only contains 21.8 seconds.
Excluding window 1 and dropping the short window and its matching control leaves three paired driving
windows (A2, A3, B2). Their means are **50.19 fps saved and 50.49 fps with both on**. The individual
differences were −0.21, −1.05 and +2.15 fps. All four races rendered correctly. Keep both off.
This test does not isolate either setting's individual effect.

The old timer included up to 127 frames of SurfaceFlinger history before the start and dropped any
interval of at least a second from the total. That could hide a stall or a lost sample. Earlier scores
remain in this log with their original measurement method. From the `mkgp-np47-road-` runs onward,
the race script selects Grand Prix by menu highlight, checks for the confirmation screen, waits for
the coin and lap counters, and allows five seconds for the start lights. The timer uses new present
timestamps for the full window, counts long stalls and rejects incomplete or non-overlapping samples.
Run `python3 -I harness/test_bench.py` to test the timer offline.

**Where the race loses frames.** In a repeat using the saved settings, the corrected timer measured
51.29 fps for [30 seconds of driving](results/bench-mkgp-np47-probe1-check-092437.json).
The [14-second Eden trace](results/trace/mkgp-np47-probe1/summary.txt) within that window saw 752
guest buffer submissions, 750 new buffers and 90 repeats in 840 refreshes. Android presented 748
frames over that same interval. The median gap between guest submissions was 17.86 ms, already
above the 16.67 ms budget. The game kept requesting one refresh per frame. It was often late
delivering the next buffer. The trace does not identify a single cause of the delay.

[Clock samples](results/trace/mkgp-np47-probe1/clocks.txt) contain device uptime in seconds, CPU
policies 4 and 7 in kHz, CPU temperature in millidegrees Celsius, GPU kHz and GPU load in percent.
During the trace (46254.459–46268.458 s), policy 4 varied from 1.74 to 2.60 GHz, policy 7 held
2.60 GHz and the GPU held 836 MHz. There was no sustained clock drop during that interval.

**Checks after the countdown.** Mario Kart Stadium, Mushroom Cup, 50cc, 12 karts, Eden RP4 np47,
PanVK 5m, 1× handheld. Each row has two 30-second windows in one race. The average is total
presented intervals divided by their combined duration. The gap between windows for input and
screenshots is excluded. A pause counts as one interval over 100 ms. The raw JSON filenames
start with `results/bench-mkgp-np47-` followed by the run label below.

| Run | Change from saved settings | Window 1 / 2 fps | Average fps | Pauses | Longest frame |
|---|---|---|---|---|---|
| road-base-a | None | 48.96 / 52.73 | 50.84 | 0 | 83 ms |
| road-f192-a | Earlier draw submission | 48.89 / 46.09 | 47.49 | 9 | 683 ms |
| drive-f192-b | Earlier draw submission | 48.02 / 49.29 | 48.66 | 3 | 300 ms |
| drive-base-b | None | 47.42 / 45.96 | 46.69 | 15 | 1,216 ms |
| drive-ubo-b | Stream uniform buffers | 52.49 / 50.83 | 51.66 | 0 | 99.97 ms |
| drive-ubo-c | Stream uniform buffers | 51.32 / 49.86 | 50.59 | 0 | 83 ms |
| drive-base-d | None | 48.82 / 49.86 | 49.34 | 5 | 250 ms |

The scripted swerves in the `road` pair put the camera against a barrier in the control race.
The `drive` races held the accelerator and left steering to Smart Steering. The saved configuration
and both changes reached the [same turn](shots/mkgp-np47-drive-base-b-r1.png) with the track
and reflections intact. Items, traffic and the number of new shaders vary by race.

- **Earlier draw submission** set `debug.eden.flush_draws=192` (default threshold 512). The direction
  of the difference flipped between pairs. The steering issue limits comparison across pairs.
  Keep the default.
- **Uniform buffers** used `debug.eden.ubo_skip=65536`, equivalent to enabling `rp4_ubo_stream`.
  The order was saved, streaming, streaming, saved. The first saved race spent 5.02 seconds in
  15 long frames, including [a 1.22-second pause](results/bench-mkgp-np47-drive-base-b-r2-094016.json).
  The other intervals in that race alone averaged 50.67 fps. All reported race averages include
  the pauses.

Over two minutes of measured driving per configuration, streaming averaged **51.12 fps**, with
zero frames over 100 ms. The previous settings averaged **48.01 fps**, with 20 such frames.
The 99th percentile frame time was 33.34 ms with streaming and 49.98 ms on the previous settings.
Even with a lower threshold of 80 ms, the count fell from 24 to 4 frames in the same two minutes.
The difference in average rate shrank from 4.97 to 1.25 fps in reverse order. Both streaming runs had the kart
[in first place](shots/mkgp-np47-drive-ubo-c-r1.png) at the banked turn. It was
[fourth](shots/mkgp-np47-drive-base-d-r1.png) there in the last control race. Different traffic,
items and cache state could account for part of the difference.

**Shader cache check.** I sampled device clocks, Linux pressure counters and the size of Eden’s
`vulkan.bin` about every 270 ms during [streaming run 1](results/trace/mkgp-np47-drive-ubo-b/),
[streaming run 2](results/trace/mkgp-np47-drive-ubo-c/) and the
[last control](results/trace/mkgp-np47-drive-base-d/). The cache grew by 164,280 and 16,188 bytes
during the streaming runs. It stayed the same size across the five pauses in the last control.
Eden queues writes on another thread, so file growth cannot identify which frames compiled shaders.
The first control's 1.22-second pause predates this logging. Its cause is still unknown.

The `pgcfg.py` per-game configuration writer now sets mode 0664 after each push, as the global
writer already did. That lets Eden save changes to a file created by the Android shell.

**Replay control.** On the original settings with the corrected timer, the Mario Kart Stadium
[staff ghost](shots/mkgp-np47-ghost-base-c-r1.png) averaged **58.62 fps** (58.19 / 59.05 fps,
`ghost-base-c`). Its longest frame was 99.97 ms. It started on [green](shots/mkgp-np47-ghost-base-c-start.png)
and reached [lap two](shots/mkgp-np47-ghost-base-c-r2.png) without computer-controlled opponents.
Grand Prix remains the 60 fps test. Two earlier launches stopped in the menus and produced no scores.

**Per-game confirmation and decision.** With both debug overrides cleared, `drive-pg-e` used only
the [Mario Kart profile](configs/per-game-rp4/0100152000022000.ini) with `rp4_ubo_stream=true`.
It measured **51.19 / 51.09 fps** in 30-second windows, **51.14 fps** combined. The 99th percentile
frame time was 33.35 ms. Two frames exceeded 100 ms (117 and 283 ms), so long stalls can still occur.
The kart was second at the [banked turn](shots/mkgp-np47-drive-pg-e-r1.png) and the
[finish straight](shots/mkgp-np47-drive-pg-e-end.png). Both screenshots show the track and
reflections rendering correctly. I kept streaming for Mario Kart alone because both paired tests
and this confirmation beat the two controls. The gap to 60 fps remains open.

To repeat with the saved profile on the RP4 build, reserve the device with `harness/devlock.sh`
and run `EDEN_PKG=dev.eden.eden_emulator.rp4 N=2 SECS=30 bash harness/run_mk8d_race.sh <new-label>`.
The route assumes 50cc, the Mushroom Cup and Smart Steering. Check the screenshots for those
conditions and release the device lock when done.

## Mario Kart Stadium CPU scheduling in Grand Prix (2026-12-12)

The saved profile still streams uniform buffers. All runs use the same Mushroom Cup race,
50cc, 12 karts, Smart Steering and handheld 1× resolution. Each row pools two timed
30-second driving windows. Pauses remain in the frame times. The diagnostic runs also
recorded a 17-second Eden trace and five seconds of Android scheduling in window one.
Tracing adds work and can affect temperature, so these runs help diagnose stalls but
do not establish a speedup.

| Run | Change from the saved profile | Window 1 | Window 2 | Combined fps | p99 ms | Longest ms |
|---|---|---:|---:|---:|---:|---:|
| `np47-drive-pg-e` | Saved settings, earlier confirmation | [51.19](shots/mkgp-np47-drive-pg-e-r1.png) | [51.09](shots/mkgp-np47-drive-pg-e-end.png) | 51.14 | 33.35 | 283 |
| `np47-sched-a` | Saved settings with tracing | [50.36](shots/mkgp-np47-sched-a-r1.png) | [53.12](shots/mkgp-np47-sched-a-end.png) | 51.74 | 33.34 | 100 |
| `np48-idle-a` | Brief wait on idle cores | [53.02](shots/mkgp-np48-idle-a-r1.png) | [53.69](shots/mkgp-np48-idle-a-end.png) | 53.36 | 33.34 | 117 |
| `np49-idle-c` | Repeat of the idle test | [51.35](shots/mkgp-np49-idle-c-r1.png) | [52.32](shots/mkgp-np49-idle-c-end.png) | 51.84 | 33.34 | 183 |
| `np48-lock-a` | Retry the kernel mutex | [53.12](shots/mkgp-np48-lock-a-r1.png) | [52.39](shots/mkgp-np48-lock-a-end.png) | 52.75 | 33.33 | 133 |
| `np49-worker-a` | Larger Vulkan batches with tracing | [49.39](shots/mkgp-np49-worker-a-r1.png) | [50.47](shots/mkgp-np49-worker-a-end.png) | 49.93 | 33.34 | 900 |
| `np50-pin-a` | Shared CPUs after driver override | [49.89](shots/mkgp-np50-pin-a-r1.png) | [50.62](shots/mkgp-np50-pin-a-end.png) | 50.26 | 33.34 | 133 |
| `np51-split-a` | Separate CPU sets for guest threads | [40.92](shots/mkgp-np51-split-a-r1.png) | [42.92](shots/mkgp-np51-split-a-end.png) | 41.92 | 49.98 | 350 |

The [baseline trace](results/trace/mkgp-np47-sched-a/summary.txt) counted 858 new frames
and 162 repeats over 1,020 refreshes. In the [overlapping scheduling sample](results/trace/mkgp-np47-sched-a/scheduling.txt),
the second guest core spent an average of 1.51 ms ready to run in frames up to 16.667 ms
and 4.74 ms in frames over 20 ms. The third went from 2.07 to 4.53 ms. These durations
can overlap. They cannot be added to predict the time a change would save.

**Vulkan worker.** Dispatching batches every 32 draws instead of four reduced
[GPU-to-worker wakeups](results/trace/mkgp-np49-worker-a/scheduling.txt) from 21,783 to
5,673 in five seconds. The two [17-second traces](results/trace/mkgp-np49-worker-a/summary.txt)
showed 50.48 and 50.38 guest frames per second. The longer timed run with batching had a
900 ms stall after the trace ended. Batching stays off.

**Decision.** The idle change averaged 53.36 fps once and 51.84 on the repeat.
The repeat had three pauses over 100 ms. The mutex test reached 52.75 once. Neither
establishes a repeatable improvement over the variation between control runs.
Two guest threads stayed on CPUs 4 and 5 in np51. The third thread's allowed set
expanded to include slower CPUs. That configuration averaged 41.92 fps. I kept the
saved profile and restored the np47 code. An earlier restart was stopped in the
menus when Android reported high temperatures. It produced no score. The later
runs started after a cooldown, without the Android scheduler trace.

**CPU placement.** PanVK assigns a common set of performance cores to emulator
threads twice per second. In np50 all three guest threads had the same allowed CPUs
during the race. That sample is another shared-CPU control. In np51 the three
threads have distinct names so that PanVK keeps managing the rendering threads
while leaving guest placement to Eden. The test requested CPUs 6 and 7 together for the third thread. Both were
sometimes unavailable at the same time.

**Reproduction.** Start from np47. Apply the [np48–50 patch](eden/experiments/np48-50.patch)
for the first four tests or the separate [np51 patch](eden/experiments/np51.patch) for
the last test. Set one Android debug property before opening the game and clear it
after stopping the test build.

| Property | Value | Purpose |
|---|---:|---|
| `debug.eden.idle_spins` | 16384 | Check briefly for an interrupt before putting an idle guest core to sleep |
| `debug.eden.lock_spins` | 256 | Retry the kernel mutex before blocking |
| `debug.eden.worker_draws` | 32 | Change worker dispatch frequency while preserving GPU submissions |
| `debug.eden.pin_guest` | 7 | Try CPUs 7, 6 and 5 at startup. PanVK overrides this |
| `debug.eden.split_guest` | 1 | Use CPU 4, CPU 5 and the pair 6–7 respectively |

The [scheduler analysis](tools/edentrace/scheduling.py) reads a local Android trace, an
Eden thread list and the Eden binary trace. It counts complete scheduling intervals and
clips both running and waiting time to guest frame boundaries. Only the aggregate
summaries are published.

## BotW at the Great Plateau and Android frame pacing (2026-12-12)

The [title screen](shots/botw-go-01.png) shows 1.9.0. Eden RP4 logged `Nce`, `Res1X`
and `Handheld`. The test ran on a verified copy of the save. It uses the original
30 fps target. The screen refreshes about every 16.66 ms, so the expected interval
is two refreshes. Each measurement counts Android presentation times, including stalls.
The [pacing report](harness/frame_pacing.py) rounds each interval to the nearest whole refresh.
The mean error measures the absolute difference from 33.322 ms across all intervals.

**From the shrine to the plateau.** On np47 with the saved PanVK 6g profile,
the [shrine walk](shots/botw-np47-shrine-walk-a-end.png) measured 28.94 fps with
57.9% of frames at two refreshes. The first [outdoor walk](shots/botw-np47-plateau-a-end.png)
averaged 24.75 fps and 54.6% with a 99th percentile of 83.31 ms. The opening panorama
was over and the controls were active. The end of the walk still showed shader
compilation. Later tests started from outdoor saves, with a warmer cache and
different camera paths. The difference between those results cannot be assigned
to a single setting.

**Pacing test.** On Android API 30 and above, Eden skips the selected pacing rate
when it waits for a swapchain image. The np52 experiment instead waits for an early
frame just before presentation, outside the queue submission mutex. It keeps
the deadline on a 30 fps schedule through a small delay and resets after a larger
stall. It does not generate or discard frames.

At a fixed viewpoint, automatic pacing measured 27.81 and 27.31 fps. The fixed
schedule measured 27.68. Adding an initial quarter-frame delay measured 27.71
but raised p99 from 66.65 to 83.28 ms. I dropped that variant.
A [separate trace](results/trace/botw-np52-plateau-walk-b/summary.txt) during a walk
measured 27.24 guest frames per second. A tutorial opened during the next walk,
so I excluded that measurement and completed the tutorial on the test copy.

The eight scored walks below used the same [controller sequence](harness/bench_botw_plateau.sh)
without tracing. Link ran back and forth on the grass for 20 seconds per window.
The [first set](shots/botw-np52-plateau-pair-r1-pre.png) used automatic, paced, paced, automatic. The [second set](shots/botw-np52-plateau-reverse-r4-end.png) reversed the order.
The camera drifted and the lighting changed during these walks.

| Order | Setting | Windows in fps | Pooled fps | Two refreshes | Mean error | Intervals of 4+ refreshes |
|---|---|---:|---:|---:|---:|---:|
| First | Automatic | 27.69 / 27.21 | 27.45 | 60.6% | 7.36 ms | 47 |
| First | Paced | 27.54 / 27.34 | 27.44 | 67.4% | 6.26 ms | 47 |
| Reversed | Automatic | 27.36 / 27.79 | 27.57 | 61.8% | 7.50 ms | 66 |
| Reversed | Paced | 27.61 / 27.36 | 27.49 | 65.0% | 6.69 ms | 47 |

Across all eight walks, automatic pacing averaged 27.51 fps and the paced runs
averaged 27.46. The share of frames arriving after two refreshes rose from 61.2%
to 66.2%. Long frames of four refreshes or more fell from 113 to 94. The 99th
percentile stayed at 66.65 ms. The longest frame was 99.97 ms on automatic and
116.63 ms with pacing. The improvement is in typical frame spacing. The game
still misses the steady 30 fps target.

**Repeating the pacing test on np53.** I loaded the same [forest view](shots/botw-np53-auto-r1-pre.png)
after the tutorial for each pair of 20-second walks. The np53 build uses the existing
per-game `Target_30` setting. The first temporary profile contained two conflicting
`use_global` entries. Eden logged `Target_Auto`, so those two walks count as automatic.
I removed the extra entry and confirmed `Target_30` in the log for the paced runs.

| PanVK driver | Pacing | Walks in fps | Pooled fps | Two refreshes | Mean error | p99 |
|---|---|---:|---:|---:|---:|---:|
| 6g AFBC, 16 heaps, skipcache 10 | Auto | 27.51 / 27.54 | 27.52 | 64.7% | 7.25 ms | 66.66 ms |
| Same | Target_30 | 27.56 / 27.24 | 27.40 | 64.1% | 7.31 ms | 83.30 ms |
| 6e AFBC, normal flushes | Auto | 26.34 / 25.99 | 26.17 | 54.3% | 9.60 ms | 83.31 ms |
| Same | Target_30 | 26.66 / 26.64 | 26.65 | 61.3% | 8.23 ms | 83.31 ms |
| 6g with normal flushes set at launch | Auto | 26.94 / 27.11 | 27.03 | 62.9% | 7.44 ms | 66.67 ms |
| Rebuilt 6g AFBC, 16 heaps, normal flushes | Auto | 26.99 / 27.01 | 27.00 | 62.8% | 7.51 ms | 83.30 ms |
| Same | Target_30 | 26.99 / 26.64 | 26.81 | 62.3% | 7.83 ms | 83.31 ms |

On the faster 6g configuration, the pacing improvement from the first route disappeared
in this view. The 6e pair did improve with pacing, but neither 6e result matched 6g with
normal flushes. Using the rebuilt driver, automatic pacing averaged 27.00 fps across
1,081 frame intervals, with 71 lasting four refreshes or more. Selecting Target_30
averaged 26.81 fps across 1,073 intervals, 80 of them at least four refreshes.
The longest interval was 99.98 ms on automatic and 116.64 ms on Target_30.
Automatic pacing remains selected. The np53 timing change is opt-in.

**Sleep and resume.** With `6g-afbc-sc10-h16`, I saw [distorted terrain](shots/botw-go-45.png)
after sleep. It [cleared on movement](shots/botw-go-46.png). Three further resumes
showed strips across the paused image on [np52](shots/botw-np52-resume-b-paused.png)
and np53 with both [automatic](shots/botw-np53-6g-sleep-paused.png)
and [30 fps pacing](shots/botw-np53-6g-pg-sleep-paused.png).
These strips cleared after pressing play. The [5m driver](shots/botw-np52-5m-long-paused.png)
and 6e with [automatic](shots/botw-np53-6e-auto-sleep-paused.png) and
[30 fps pacing](shots/botw-np53-6e-sleep-paused.png) resumed cleanly in these checks.

I then kept the same 6g binary, 16 tiler heaps, compression and automatic pacing.
The single change was `debug.mesa.panvk.rp4.skipcache=0` at startup. PanVK reads
this value once on first use. I cleared the override after launch. This restored
the GPU cache flushes at the end of fragment and vertex/tiler jobs. Both [short](shots/botw-np53-6g-flush-sleep-paused.png)
and [108-second](shots/botw-np53-6g-flush-long-paused.png) sleeps resumed cleanly
and the [resumed game](shots/botw-np53-6g-flush-long-after-8.png) looked correct.
The result implicates skipped flushes in the pause-screen issue. A single occurrence
of the terrain distortion leaves its cause uncertain.

**Saved profile.** The [per-game driver patch](panvk/0004-botw-afbc-h16.patch) keeps
compression and 16 tiler heaps with the standard flushes. I built it on the 6g source,
gave it a new zip name so Eden would extract it, and verified the package hash on
the handheld. These runs used no temporary overrides. See the [starting view](shots/botw-np53-h16-auto-r1-pre.png),
[walk one](shots/botw-np53-h16-auto-r1-end.png) and [walk two](shots/botw-np53-h16-auto-r2-end.png).
The [paused image](shots/botw-np53-h16-auto-sleep-paused.png) and [resumed game](shots/botw-np53-h16-auto-sleep-after-8.png)
were clear, as were the [paused](shots/botw-np53-h16-pg-sleep-paused.png) and
[resumed](shots/botw-np53-h16-pg-sleep-after-8.png) views with Target_30.
This is a short test of one area.

The [saved profile](configs/per-game-rp4/01007EF00011E000.ini) uses automatic pacing.
Across the two walks it averaged **27.00 fps**. Only 62.8% of frame intervals
matched two refreshes. The 99th percentile was 83.30 ms and the longest frame
was 99.98 ms. This gives up 0.52 fps compared with the faster driver
that showed artifacts. The game still falls short of steady 30 fps.
I archived the benchmark copy separately, restored the original save and matched
each file against its pre-test SHA-256 digest.

To repeat, load the outdoor autosave after the map tutorial on a test copy.
Reserve the device with `harness/devlock.sh` and run
`bash harness/bench_botw_plateau.sh <new-label>` with Eden RP4 in the foreground.
Check the two screenshots for camera direction and any menu or quest prompts.
Release the device lock when finished. For the first route use the prefixes
`botw-np52-plateau-pair` and `botw-np52-plateau-reverse`. For the saved driver use
`botw-np53-h16-auto` and `botw-np53-h16-pg` in [the raw results](results/).

## Grand Prix and guest mutexes (2026-12-12)

The previous idle and scheduler experiments changed how the host parks a CPU thread.
This experiment targets the game's mutex wait queue one step earlier. During a short
contention the owner may release the lock before another thread has finished queuing.
A brief delay gives the owner time to do so. An atomic counter indexed by the lock
address tells Eden when to stop waiting. A collision can end the delay early.
The existing scheduler still checks the tag, queues waiters, manages priority
inheritance and transfers ownership. The counter never grants ownership.

**Three instrumented races.** The [np54 diagnostic patch](eden/experiments/np54.patch)
applies to the np53 build (commit `7014d4e`). Each race used 50cc, twelve karts,
Mario Kart Stadium, 1× handheld and uniform buffer streaming. Each row has one
24-second driving window per race section. The timing started after the countdown
and a log check that took about six seconds. Each test ran once in each position.
The emulator resampled `debug.eden.guest_spins` every 128 lock requests on each
host thread. I switched at the start of each window's input lead-in and verified
the property. In races A, B and C the limits were (0, 2048, 8192), (8192, 0, 2048)
and (2048, 8192, 0) respectively.

| Maximum loop iterations | Early fps | Middle fps | Late fps | Pooled fps | One refresh | Over 100 ms |
|---|---:|---:|---:|---:|---:|---:|
| Off | [46.86](shots/mkgp-np54-arb-a-r1.png) | [51.77](shots/mkgp-np54-arb-b-r2.png) | [53.19](shots/mkgp-np54-arb-c-end.png) | 50.61 | 82.5% | 2 |
| 2,048 | [51.69](shots/mkgp-np54-arb-c-r1.png) | [54.48](shots/mkgp-np54-arb-a-r2.png) | [53.65](shots/mkgp-np54-arb-b-end.png) | 53.27 | 88.0% | 0 |
| 8,192 | [52.36](shots/mkgp-np54-arb-b-r1.png) | [57.10](shots/mkgp-np54-arb-c-r2.png) | [56.02](shots/mkgp-np54-arb-a-end.png) | 55.16 | 91.9% | 0 |

The [six-second traces](results/trace/mkgp-np54-arbitration.json) inside each window
showed 167.77, 62.74 and 27.15 calls to join the wait queue per guest frame,
respectively. The busiest lock accounted for 79% of requests in the first control.
In that trace, 66.4% of requests saw a release on the same address within 10 µs.
Several requests can share a release. These gaps do not measure individual wait durations.

The [trace reader](tools/edentrace/arbitration.py) counts requests and queued waits
inside whole intervals between guest frame submissions. Guest threads can change
host threads during a wait. The report avoids pairing endpoints by host thread.
Presentation rates use all Android intervals recorded in the 24-second windows.
The [pacing calculation](harness/frame_pacing.py) counts frames delivered on the next
display refresh. Different traffic, starting temperatures and profiling overhead
limit precision. Android briefly reported CPU thermal status 4 during the third
start and returned to 0 before the second temperature check. All nine timed windows
completed. The untraced test below uses the established two-window protocol.

**Confirmation without tracing.** Eden RP4 np55 has a per-game setting. The
default is zero. The live log confirmed 1× handheld, streaming on and the
expected CPU setting for each race. Timing used two 30-second windows per
race after the countdown, with the accelerator held and Smart Steering on.
The start, middle and end screenshots show the racing HUD. The menu capture
in the first run stalled before the Grand Prix prompt. This delayed the
start and warmed the device. The second run used a fresh launch after cooling.
The two test races bracket the control in the table.

| Build and setting | Driving windows (fps) | Pooled fps | One refresh | p99 ms | Longest ms | Over 100 ms | GPU busy |
|---|---|---:|---:|---:|---:|---:|---:|
| np47 previous profile | 51.19 / 51.09 | **51.14** | 84.2% | 33.35 | 283.25 | 2 | 49.0% |
| [np55 A, 8,192](shots/mkgp-np55-lock-a-end.png) | 53.19 / 53.72 | **53.45** | 88.8% | 33.34 | 133.30 | 1 | 57.6% |
| [np55 control, off](shots/mkgp-np55-auto-a-end.png) | 51.99 / 49.39 | **50.69** | 84.0% | 33.36 | 283.24 | 3 | 47.9% |
| [np55 B, 8,192](shots/mkgp-np55-lock-b-end.png) | 54.39 / 55.89 | **55.14** | 93.0% | 33.33 | 549.83 | 3 | 55.7% |
| np55 A and B together | 53.19 / 53.72 / 54.39 / 55.89 | **54.30** | 90.9% | 33.33 | 549.83 | 4 | 56.6% |

The two tests together gained **3.61 fps** over the same-build
control. Single-refresh intervals improved from 84.0% to
90.9%. The 99th percentile still takes two refreshes. Opponents and
items vary from race to race, and these short runs do not establish sustained
performance over a whole cup. The gap to 60 fps is **5.70 fps**.

There were four pauses over 100 ms in 120 seconds with the setting on and
three in 60 seconds with it off. The longest was **550 ms** about 12 seconds
into the repeat. The app log did not identify a cause. The pause counts
towards both the rate and the pacing results. A better average still leaves
noticeable stutter. Android reported elevated skin temperature during all
three races. There was a cooldown between launches.

I saved `rp4_guest_spins=8192` only in [Mario Kart's profile](configs/per-game-rp4/0100152000022000.ini).
It keeps uniform buffer streaming and the integer shader output fix for reflections.
The [raw captures](results/) use the prefixes `mkgp-np55-lock-a`, `mkgp-np55-auto-a`
and `mkgp-np55-lock-b`. To pool the two enabled races run
`python3 -I harness/frame_pacing.py 60 results/bench-mkgp-np55-lock-[ab]-r[12]-*.json`.

## Great Plateau forest and fragment barriers (2026-12-12)

Breath of the Wild 1.9.0 booted in Eden RP4 np55 with native CPU execution
(NCE), handheld mode, 1× scale, automatic pacing and PanVK `6g-afbc-h16`.
Mario Kart's mutex setting remained at its default of zero. The only change
under test was `rp4_lazy_fb`. It lets Eden keep drawing into the same render
pass after a guest fragment barrier until a later draw reads a render target
or another operation ends the pass.

I launched the game four times, using the same outdoor autosave on a fresh
copy each time. Each launch had two [20-second walks](harness/bench_botw_plateau.sh)
without tracing. The start order was off, on, on, off, with a cooldown
between tests. The screenshots show the same trees, foreground rock and HUD
in all four tests. I restored the original save and compared every file with
the pre-test SHA-256 manifest after each launch.

| Launch | Walks (fps) | Pooled fps | Two refreshes | p99 ms | Longest ms | Over 100 ms | GPU busy |
|---|---|---:|---:|---:|---:|---:|---:|
| 1. Off [start](shots/botw-np55-forest-base-r1-pre.png) · [end](shots/botw-np55-forest-base-r2-end.png) | 27.04 / 26.76 | **26.90** | 58.6% | 83.30 | 99.98 | 0 | 88.7% |
| 2. On [start](shots/botw-np55-forest-fb-r1-pre.png) · [end](shots/botw-np55-forest-fb-r2-end.png) | 27.61 / 27.29 | **27.45** | 60.8% | 83.30 | 116.63 | 1 | 88.6% |
| 3. On [start](shots/botw-np55-forest-fb2-r1-pre.png) · [end](shots/botw-np55-forest-fb2-r2-end.png) | 26.89 / 26.91 | **26.90** | 59.2% | 83.31 | 99.97 | 0 | 88.7% |
| 4. Off [start](shots/botw-np55-forest-base2-r1-pre.png) · [end](shots/botw-np55-forest-base2-r2-end.png) | 26.69 / 26.91 | **26.80** | 61.0% | 83.31 | 99.98 | 0 | 89.2% |
| Off together | 27.04 / 26.76 / 26.69 / 26.91 | **26.85** | 59.8% | 83.30 | 99.98 | 0 | 88.9% |
| On together | 27.61 / 27.29 / 26.89 / 26.91 | **27.17** | 60.0% | 83.31 | 116.63 | 1 | 88.6% |

The first pair favored deferral by 0.55 fps. The second pair measured
26.90 fps on and 26.80 off. Across all
four launches, the difference was +0.32 fps. The enabled
result varied by 0.55 fps between launches. I left the
[saved profile](configs/per-game-rp4/01007EF00011E000.ini) unchanged.
Only 59.8% of its frame intervals matched the
33.3 ms target. The gap to steady 30 fps is visible in the long frames.

**Where the renderer waits.** On each of the first two launches I recorded
a separate ten-second trace during a third walk. These traces are excluded
from the scores. The [control](results/trace/botw-np55-forest-base/passes.txt) and
[test](results/trace/botw-np55-forest-fb/passes.txt) counted 170.7 and 166.9 render
passes per guest frame. Consecutive passes with matching framebuffer ID
and dimensions fell from 29.55 to 26.37. In the 1024×576 scene buffer
with five attachments, consecutive matches increased from 7.36 to
8.74 per frame. These counts indicate repeated use of a framebuffer.
They do not measure bandwidth. The game uses internal buffers smaller than
1280×720 even at native handheld scale.

The [control timing](results/trace/botw-np55-forest-base/summary.txt) shows 4,725 Vulkan
submissions over 271 presentations. The [test timing](results/trace/botw-np55-forest-fb/summary.txt)
shows 4,771 over 273. The Vulkan worker spent 562 and 542 ms per second
inside submission calls. This includes time waiting on the driver and can
overlap rendering on the GPU.

The [trace reader](tools/edentrace/renderpasses.py) now resolves ARM64
return addresses at the preceding call instruction, handles deferred clears
explicitly and tracks consecutive framebuffer IDs separately per thread.
It counts only complete guest intervals. Use the matching unstripped library
when resolving symbols. The table uses [Android presentation intervals](results/)
from `botw-np55-forest-{base,fb,fb2,base2}-r[12]`.

### Display crop and Mali job dependencies

I ran a separate diagnostic on the saved profile, excluded from the scores.
The [display log](results/trace/botw-np55-forest-gpu/display.txt)
shows a 1920×1080 backing image and a 1280×720 crop after initialization.
Eden logs a change whenever the image or crop size changes. The crop stayed
at 1280×720 through the [forest walk](shots/botw-np55-forest-gpu-logged-end.png).
Internal scene buffers can still be 1024×576.

PanVK recorded 38,666 completed jobs in three seconds. In the
[fragment slot](results/trace/botw-np55-forest-gpu/queues.txt) the
reader attributed 1,378 ms to work from readiness through completion,
1,585 ms to dependencies (53%) and 19 ms to gaps before submission.
The [call stacks](results/trace/botw-np55-forest-gpu/stacks.txt)
linked 317 ms of those dependency gaps to image copies, 307 ms to ordinary
buffer copies and 178 ms to buffer uploads on the separate upload command
buffer. The analysis follows the dependency that finished last. This estimates
where the pixel work waited. It cannot predict the speedup from changing a copy.

For reproduction, activate PanVK's [atom tracer](panvk/README.md) with a
three-second window starting 56 seconds after the driver loads. Save the
output to a fresh path within the Eden RP4 files directory. Run
[analyze.py](tools/atrace/analyze.py) and [stacks.py](tools/atrace/stacks.py)
with the corresponding np55 library. Use the reported slot times in ms.
The tool's @60 and @50 columns are reference rates. The archive contains
only the summaries. I cleared the diagnostic properties and verified
the restored save and game profile.

## BotW image copies on the Great Plateau (2026-12-12)

The GPU trace pointed to two types of copy. I tested one setting at a
time in Eden RP4 np55, starting each launch from the same forest save.
The game was still version 1.9.0 on NCE at 1× handheld scale with
`6g-afbc-h16`, normal GPU cache flushes and automatic pacing. All timings
below use the same two 20-second walks after loading, without tracing.
The control combines the two default launches from the previous section.
I tested the buffer option between the two image-copy launches.

* `rp4_drawcopy` uses a point-sampled draw to copy eligible color images
  of the same format. This avoids moving that work to the compute queue
  and back. Ineligible copies use the regular transfer path.
* `rp4_copy_vtxonly` narrows the synchronization stages for buffer copies
  whose destination was used only before rasterization.

| Profile | Walks (fps) | Pooled fps | Two refreshes | p99 ms | Longest ms | Over 100 ms | GPU busy |
|---|---|---:|---:|---:|---:|---:|---:|
| Control | 27.04 / 26.76 / 26.69 / 26.91 | **26.85** | 59.8% | 83.30 | 99.98 | 0 | 88.9% |
| Image A [start](shots/botw-np55-forest-draw-r1-pre.png) · [end](shots/botw-np55-forest-draw-r2-end.png) | 28.69 / 28.59 | **28.64** | 64.3% | 66.65 | 99.97 | 0 | 89.7% |
| Buffer [start](shots/botw-np55-forest-vtx-r1-pre.png) · [end](shots/botw-np55-forest-vtx-r2-end.png) | 27.06 / 26.99 | **27.03** | 62.8% | 66.69 | 116.64 | 1 | 87.2% |
| Image B [start](shots/botw-np55-forest-draw2-r1-pre.png) · [end](shots/botw-np55-forest-draw2-r2-end.png) | 28.59 / 28.66 | **28.62** | 64.5% | 66.65 | 99.97 | 0 | 89.2% |
| Image A and B | 28.69 / 28.59 / 28.59 / 28.66 | **28.63** | 64.4% | 66.65 | 99.97 | 0 | 89.4% |

**Saved the image-copy setting for BotW only.** The [saved profile](configs/per-game-rp4/01007EF00011E000.ini)
gained **1.78 fps**, with 64.4% of
intervals at two refreshes compared with 59.8% on
the control. The 99th percentile changed from 83.30 to
66.65 ms. There is still a **1.37 fps** gap and
uneven frame delivery. The buffer option stayed off.

**Tracing the change.** I took a separate ten-second sample during the
third walk of trial A. In the [control](results/trace/botw-np55-forest-base/passes.txt),
image transfers ended 13.74 passes per guest frame. The [image test](results/trace/botw-np55-forest-draw/passes.txt)
shows no ends attributed to that call. The blit shader's read barrier
ended 44.25 passes per frame. Total passes rose from 170.7 to 229.4,
while the Vulkan worker's [time inside submission calls](results/trace/botw-np55-forest-draw/summary.txt)
fell from 562 to 504 ms per second. These times include waits.

**Resume check.** After the two scored walks in trial B I sent the game
to the background and turned off the display for 42 seconds. The app kept
the same PID. I checked the [paused image](shots/botw-np55-forest-draw2-sleep-paused.png),
[resumed play](shots/botw-np55-forest-draw2-sleep-after-8.png) and [end of the next walk](shots/botw-np55-forest-draw2-resume-end.png)
and saw no horizontal strips or broken terrain. That walk measured **29.04 fps**
with p99 66.65 ms. It is excluded from the table. This is a
short test in one area. The [raw results](results/) use
`botw-np55-forest-{draw,vtx,draw2}-r[12]` and `botw-np55-forest-draw2-resume`.
The original save matched its file hashes after every test. The handheld
profile matched both image trials byte for byte.

## BotW pacing after the image-copy change (2026-12-12)

I rechecked the two options that had given mixed results before changing
image copies. Eden RP4 np55 reported handheld, 1× resolution, NCE and
`rp4_drawcopy=true` throughout. The [previous four walks](#botw-image-copies-on-the-great-plateau-2026-12-12)
provide the automatic pacing comparison. Both new paced launches logged
`Target_30`. The separate barrier test used `Target_Auto`.

| Image copies by draw | Walks (fps) | Pooled fps | Two refreshes | Mean error ms | Four or more refreshes | p99 ms | Longest ms |
|---|---|---:|---:|---:|---:|---:|---:|
| [Automatic](shots/botw-np55-forest-draw2-r2-end.png) | 28.69 / 28.59 / 28.59 / 28.66 | **28.63** | 64.4% | 6.99 | 5.7% | 66.65 | 99.97 |
| [Automatic + deferred barriers](shots/botw-np55-forest-both-r2-end.png) | 28.61 / 28.69 | **28.65** | 64.5% | 6.79 | 5.1% | 66.65 | 83.31 |
| [30 fps pacing A](shots/botw-np55-forest-pace-r2-end.png) | 28.44 / 28.49 | **28.46** | 74.6% | 4.75 | 2.9% | 66.65 | 83.31 |
| [30 fps pacing B](shots/botw-np55-forest-pace2-r2-end.png) | 29.06 / 28.64 | **28.85** | 74.6% | 4.58 | 1.7% | 66.64 | 83.30 |
| [30 fps pacing combined](shots/botw-np55-forest-pace2-r2-end.png) | 28.44 / 28.49 / 29.06 / 28.64 | **28.65** | 74.6% | 4.66 | 2.3% | 66.65 | 83.31 |

On the 60 Hz screen, a 30 fps frame should last two refreshes. The
[mean error](harness/frame_pacing.py) is the average absolute difference
between each interval and two refreshes. Four or more refreshes take
about 67 ms or longer.

**Saved 30 fps pacing with image copies by draw.** Both launches put
74.6% of frames on time. Intervals of four or more refreshes fell from
131 of 2,292 to 53 of 2,294. The 0.02 fps change from automatic pacing
is too small to establish a speed gain. The reason to keep this setting
is smoother delivery. Deferring fragment barriers separately changed the
average by 0.02 fps and left the timing distribution close to automatic.
That option remains off.

Across the full set of changes the forest average rose from 26.85 to
**28.65 fps**. The share of two-refresh intervals rose from 59.8% to 74.6%.
The target is still a steady 30 fps. Lighting varied between launches,
including a moving shadow across the second paced walk. The sample
covers a short route, with no combat or travel into another region.

**Checks beyond the scoring windows.** After the last pair I sent the game
to the background for a 42-second screen-off test. The same process
resumed. I saw no horizontal streaks or broken terrain in the
[paused view](shots/botw-np55-forest-pace2-sleep-paused.png),
[resumed view](shots/botw-np55-forest-pace2-sleep-after-8.png) or
[following walk](shots/botw-np55-forest-pace2-resume-end.png).
That extra walk averaged 28.86 fps and 73.4% of intervals hit two refreshes.

On a fresh launch with the [saved profile](configs/per-game-rp4/01007EF00011E000.ini)
I loaded the Shrine of Resurrection on a separate copy and repeated the earlier
20-second input sequence. The walk measured **29.96 fps** with
91.3% of intervals at two refreshes and p99
49.99 ms. I checked the [starting view](shots/botw-np55-shrine-saved-pre.png)
and [end of the walk](shots/botw-np55-shrine-saved-end.png).
The original save matched its SHA-256 manifest after each launch.
The diagnostic runs and resume checks are separate from the forest score.

To pool the four timed walks on the final profile run
`python3 -I harness/frame_pacing.py 30 results/bench-botw-np55-forest-{pace,pace2}-r[12]-*.json`.
The [other timings](results/) use `botw-np55-forest-both-r[12]`,
`botw-np55-forest-pace2-resume` and `botw-np55-shrine-saved`.

## Grand Prix with a longer guest mutex wait (2026-12-12)

On Eden RP4 np55 I repeated the Mario Kart Stadium 50cc race with 12 karts,
1× handheld resolution, uniform buffer streaming and Smart Steering. Each
row covers two 30-second windows per race, after the countdown. The figures
pool every SurfaceFlinger interval including stalls. The only change in
the test profile was an increase in the maximum delay before waiting for a
guest lock. Releases can still end the delay early.

| Maximum iterations | 30 s windows in fps | Combined fps | One refresh | p99 ms | Longest ms | Over 100 ms | Mean GPU load |
|---|---|---|---|---|---|---|---|
| [8,192, two races](#grand-prix-and-guest-mutexes-2026-12-12) | 53.19 / 53.72 / 54.39 / 55.89 | **54.30** | 90.9% | 33.33 | 549.83 | 4 | 56.6% |
| [16,384, race A](shots/mkgp-np55-longspin-a-r1.png) | 56.75 / 55.52 | **56.14** | 93.3% | 33.33 | 66.63 | 0 | 56.3% |
| [16,384, race B](shots/mkgp-np55-longspin-b-r1.png) | 56.85 / 54.85 | **55.85** | 94.0% | 33.33 | 333.24 | 3 | 55.8% |
| 16,384, two races | 56.75 / 55.52 / 56.85 / 54.85 | **56.00** | 93.6% | 33.33 | 333.24 | 3 | 56.0% |

I checked the [first race](shots/mkgp-np55-longspin-a-end.png) and
[repeat](shots/mkgp-np55-longspin-b-end.png) for correct track detail, HUD,
lighting and lap progression. In race B a USB log read stalled in the menus.
A second read on the handheld agreed with the first. No log transfers were
running during either timed window. The extra minute in the menus gave the
handheld more time to warm up before the second race.

**CPU trace.** I ran one separate race with the 8,192 setting and recorded
a [16-second Eden trace](results/trace/mkgp-np55-queues-a-r1/summary.txt)
inside the first timed window. This [race](shots/mkgp-np55-queues-a-r1.png)
averaged 55.47 fps over both windows. It is excluded from the comparison.
The [six-second Android scheduling trace](results/trace/mkgp-np55-queues-a-r1/scheduling.txt)
covered 340 complete guest intervals. On the second and third guest threads,
mean ready time rose from 1.60 and 2.41 ms in intervals up to 16.667 ms to
4.40 and 4.86 ms in intervals over 20 ms. Waits following wakeups accounted
for 610 of 850 ms and 856 of 1,095 ms of ready time respectively. The
[reader](tools/edentrace/scheduling.py) reports complete waits separately
from waits clipped to a frame. Waits can overlap between threads.

Reproduce the two test races with
`python3 -I harness/frame_pacing.py 60 results/bench-mkgp-np55-longspin-{a,b}-r[12]-*.json`.

**Decision.** Both races beat the earlier two-race average, so I saved
`Cpu.rp4_guest_spins=16384` for [Mario Kart alone](configs/per-game-rp4/0100152000022000.ini).
Both test profiles were identical. The original 8,192 profile and the new
one differ by that setting alone. Android briefly reported CPU thermal
status 4 at the end of each launch, after the timed windows. The two
samples are short, and traffic and thermals vary between races. Three
pauses exceeded 100 ms on the second attempt. The remaining gap is
4.00 fps, and consistent 60 fps gameplay remains unverified.

## Mario Kart game thread priority (2026-12-12)

In the previous trace, a runnable game thread could wait several milliseconds
for a CPU. I tried raising the priority of Eden’s three game threads, leaving
the fourth emulated core, Vulkan worker, GPU thread and presentation thread
unchanged. All of them retained access to CPUs 4 through 7. I checked the
effective Android nice values and allowed CPUs before each timed race.

The [np56 experiment](eden/experiments/np56.patch) applies to the np55 source
at `cc33073`. I set `debug.eden.game_nice=-4` on the first and third launches,
clearing it after each test. In the middle race the property was absent and
all game threads had nice 0. The settings for idle waits and Vulkan worker
placement were inactive in every test. The three launches used identical
profiles, including the 16,384 iteration limit. For np57 I removed the
experimental controls and tested a per-game switch with no priority property.

I used the same Mario Kart Stadium 50cc route and 12-kart field as before.
Each race contributed two consecutive 30-second samples of gameplay, with
a screenshot check between samples. All were at 1× handheld resolution.
I included every hitch. During the priority races, Android reported CPU thermal status 4 in four
isolated samples, one in the first race, two in the repeat and one on np57.
The peak reading was 94.3 °C on the repeat. Each sample returned to status
0 or 3 at the next five-second check. The device cooled between launches.
Traffic and heat still vary.

| Race or group | 30 s windows in fps | Combined fps | One refresh | p99 ms | Longest ms | Over 100 ms | Mean GPU load |
|---|---|---|---|---|---|---|---|
| Saved profile on np55 | 56.75 / 55.52 / 56.85 / 54.85 | **56.00** | 93.6% | 33.33 | 333.24 | 3 | 56.0% |
| [np56-nice-a](shots/mkgp-np56-nice-a-r1.png) | 57.79 / 56.25 | **57.02** | 95.3% | 33.33 | 149.94 | 1 | 59.7% |
| [np56-base-a](shots/mkgp-np56-base-a-r1.png) | 55.55 / 55.49 | **55.52** | 93.0% | 33.33 | 216.60 | 3 | 58.4% |
| [np56-nice-b](shots/mkgp-np56-nice-b-r1.png) | 55.62 / 57.12 | **56.37** | 95.4% | 33.33 | 416.53 | 3 | 56.5% |
| [np57-priority-a](shots/mkgp-np57-priority-a-r1.png) | 57.22 / 56.79 | **57.00** | 95.2% | 33.33 | 116.63 | 1 | 47.8% |
| Both priority trials on np56 | 57.79 / 56.25 / 55.62 / 57.12 | **56.70** | 95.3% | 33.33 | 416.53 | 4 | 58.1% |
| All races with higher priority | 57.79 / 56.25 / 55.62 / 57.12 / 57.22 / 56.79 | **56.80** | 95.3% | 33.33 | 416.53 | 5 | 54.6% |

I checked the [first trial](shots/mkgp-np56-nice-a-end.png),
[normal priority](shots/mkgp-np56-base-a-end.png),
[repeat](shots/mkgp-np56-nice-b-end.png) and
[per-game trial](shots/mkgp-np57-priority-a-end.png). The track lighting,
road surface, vehicles and HUD remained visible. The screenshots sample
individual moments. Frame timings come from Android, independent of the
overlay. The experiment used `results/bench-mkgp-np56-{nice-a,base-a,nice-b}-r[12]-*.json`
and `results/bench-mkgp-np57-priority-*-r[12]-*.json`. Recompute any group
with `python3 -I harness/frame_pacing.py 60` followed by the capture paths.

**Decision.** I enabled `Cpu.rp4_guest_priority=true` in the
[Mario Kart profile](configs/per-game-rp4/0100152000022000.ini).
The three races with higher priority averaged **56.80 fps** overall.
Their share of single-refresh intervals was consistent at 95.2–95.4%,
compared with 93.0% in the same-build control and 93.6% in the earlier
np55 races. The gain is modest. Five pauses exceeded 100 ms in 180 s,
including one lasting 417 ms. In the first window on np57, reported GPU
load fell to 40.1% at 836 MHz. It returned to 55.4% in the second window.
There was no change to rendering settings and I have no explanation for
the low utilization sample. I used presentation timestamps for scoring.

The np57 race alone averaged 57.00 fps. The pooled number includes the
two trials with the equivalent temporary setting on np56. Neither reaches
60 fps. These runs cover the first two laps on one course. They do not
establish thermal stability over an entire cup.

## BotW forest uploads and presentation (2026-12-12)

Version 1.9.0 ran on NCE with 1× handheld rendering, the 6g AFBC driver
with 16 tiler heaps and normal flushes, copies by draw and 30 fps pacing.
The [display crop](results/trace/botw-np57-uploads-cubo/crop.txt) reached
1280×720, as before. This is the displayed image size. The game also uses
smaller internal rendering buffers.

Each measured launch used a verified copy of the same Great Plateau save and two
20-second walks. The [input sequence](harness/bench_botw_plateau.sh)
moves across the forest clearing and back. Each row pools the Android
presentation intervals. A frame on cadence lasts two display refreshes.
The mean error is the absolute deviation in ms from two refreshes. The
last column counts frames that lasted at least four refreshes.

| Change | 20 s walks in fps | Pooled fps | On cadence | Mean error | p99 ms | Max ms | ≥4 refreshes |
|---|---|---|---|---|---|---|---|
| [Saved profile before this test](shots/botw-np55-forest-pace2-r2-end.png) | 28.44 / 28.49 / 29.06 / 28.64 | **28.65** | 74.6% | 4.66 | 66.65 | 83.31 | 53 / 2294 |
| [Diagnostic, saved settings](shots/botw-np57-uploads-a-r2-end.png) | 28.71 / 28.51 | **28.61** | 72.7% | 5.18 | 66.65 | 99.97 | 37 / 1147 |
| [Diagnostic, compute streaming](shots/botw-np57-uploads-cubo-r2-end.png) | 29.71 / 29.71 | **29.71** | 69.7% | 5.16 | 50.00 | 66.65 | 7 / 1190 |
| [Compute streaming alone](shots/botw-np57-forest-stream-a-r2-end.png) | 29.59 / 29.41 | **29.50** | 75.3% | 4.28 | 50.19 | 66.65 | 11 / 1181 |
| [Streaming and grouped uploads](shots/botw-np58-forest-group-a-r2-end.png) | 29.73 / 29.93 | **29.83** | 75.4% | 4.19 | 50.00 | 66.65 | 6 / 1194 |
| [Streaming and display change](shots/botw-np59-forest-fence-a-r2-end.png) | 29.51 / 29.58 | **29.55** | 79.0% | 3.54 | 50.00 | 66.64 | 2 / 1183 |
| [All three, A](shots/botw-np60-forest-pair-a-r2-end.png) | 29.76 / 29.98 | **29.87** | 81.9% | 3.03 | 49.99 | 66.64 | 1 / 1196 |
| [All three, B](shots/botw-np60-forest-check-sleep-r2-end.png) | 29.96 / 30.01 | **29.98** | 83.5% | 2.75 | 49.99 | 50.03 | 0 / 1201 |
| [All three, combined](shots/botw-np60-forest-check-sleep-r2-end.png) | 29.76 / 29.98 / 29.96 / 30.01 | **29.93** | 82.7% | 2.89 | 49.99 | 66.64 | 1 / 2397 |

The first two np57 runs used the driver tracer for three seconds during
the first walk and upload counters throughout. The grouped upload test
used the counters only. I excluded these diagnostic rows and the extra
walks recorded for tracing or resume checks from the combined result.
Both np60 runs used the same per-game settings with no temporary
graphics overrides. Different light, camera positions and temperatures
limit comparisons between launches.

### What interrupted the rendering

In twenty samples of roughly two seconds each, the baseline averaged 557
uploads per sample inside an active render pass. Of these, 387 supplied
compute uniform buffers. Streaming those inputs through an existing mapped
buffer cut the total to 276. Compare the [baseline counters](results/trace/botw-np57-uploads-a/uploads.txt)
and [streaming counters](results/trace/botw-np57-uploads-cubo/uploads.txt).
The two [baseline](results/trace/botw-np57-uploads-a/stacks.txt) and
[streamed](results/trace/botw-np57-uploads-cubo/stacks.txt) GPU traces also
attributed 324 and 271 ms of fragment dependency waits to in-order
buffer transfers. Some passes would have ended for the compute dispatch
anyway. Fewer interruptions alone do not predict a frame rate.

The [np58 test](eden/experiments/np58.patch) combined neighboring
CPU-modified pages in the same buffer. The mean number of in-order uploads
per sample fell from about 1,146 to [571](results/trace/botw-np58-forest-group-a/uploads.txt).
The upload path checks both GPU modification trackers, the mapping and the
buffer end. It stops on the first ineligible page. The original transfer
barriers and upload ordering checks still run. The [boundary tests](eden/test_uploads.py)
exercise the code in the Eden patch.

### Display timing

The [np58 trace](results/trace/botw-np58-forest-group-a/presentation.txt)
showed calls starting 33.08 to 33.60 ms apart but returning 13.22 to
54.91 ms apart. The app already waited for a fence confirming that its
copy to the display image had finished. With a binary semaphore on the
same copy, the [PanVK release path](panvk/0003-rp4-g77-perf-cumulative.patch)
could submit more work and wait behind newer draws.

The [np59 test](eden/experiments/np59.patch) kept both input waits,
the final layout transition and the host fence. After a successful fence
wait, the app presents without signaling or waiting on the redundant
binary semaphore. Vulkan permits [zero presentation waits](https://docs.vulkan.org/refpages/latest/refpages/source/VkPresentInfoKHR.html)
and specifies [visibility of available writes](https://docs.vulkan.org/refpages/latest/refpages/source/vkQueuePresentKHR.html).
The ordinary semaphore path still applies when the host wait is disabled.

The [np59 trace](results/trace/botw-np59-forest-fence-a/presentation.txt)
measured 1.34 ms per presentation call versus 4.51 ms on np58. These
two tests isolate different changes relative to the compute streaming
run. They differ in both grouping and presentation. The
[combined np60 trace](results/trace/botw-np60-forest-pair-a/presentation.txt)
averaged 2.17 ms. This interval includes time waiting to acquire the
submit mutex. The [trace reader](tools/edentrace/presentation.py) uses a
separate walk from the scored pairs. Only SurfaceFlinger timestamps
contribute to the reported frame rates.

For the np58 and np59 tests, apply each experimental patch separately to
the Eden source represented by tuning repository commit `3548269`.
Use `debug.eden.upload_pages=8` with np58 or `debug.eden.fence_only=1`
with np59. The [np60 source](eden/rp4-tuning.diff) uses per-game settings
instead. Recompute the combined result with
`python3 -I harness/frame_pacing.py 30 results/bench-botw-np60-forest-{pair-a,check-sleep}-r[12]-*.json`.

**Sleep check.** After the two walks in B, I suspended the app and put
the screen to sleep for 42 seconds. The same process resumed. I checked
the [paused view](shots/botw-np60-forest-check-sleep-sleep-paused.png),
[resumed scene](shots/botw-np60-forest-check-sleep-sleep-after-8.png)
and [following walk](shots/botw-np60-forest-check-sleep-resume-end.png).
The walk after resume averaged 30.01 fps, with
95.2% of frames lasting two refreshes. The
original save matched its full hash manifest after each launch.

**Decision.** Keep all three changes in the [BotW profile](configs/per-game-rp4/01007EF00011E000.ini).
In 80 seconds at each setting the count of frames lasting at least
four refreshes fell from 53 to one. The HUD, grass, rocks, shadows and
character remained visible on both completed launches. Timing still
varies, and these short walks cover only one outdoor area. The CPU
reported thermal severity 4 for one reading during the earlier diagnostics.
Neither scored np60 pair reached that level.

A separate np60 launch froze before the title screen. The first guest
fault was a store to address `0x1f8` at a thread entry point. A null
instruction fetch followed. This launch yielded no gameplay intervals
and counts as a stability failure. The next start with identical settings
completed both walks and the sleep test. The cause of the failed launch
needs a separate check. BotW remains below the steady 30 fps target.

## BotW display timing and NCE thread state (2026-12-12)

### Asking Android for a presentation time

With the same forest save on np60, [np61](eden/experiments/np61.patch)
requested a [Vulkan presentation time](https://docs.vulkan.org/refpages/latest/refpages/source/VkPresentTimeGOOGLE.html)
24 ms beyond the host deadline. When a frame was ready early, Eden could
send it up to 8 ms sooner. The driver reported support. Two
[walks](shots/botw-np61-forest-time-a-r2-end.png) measured **29.83 / 29.68**
fps. The combined 29.76 fps was a little slower than 29.93, although
the share of frames presented at two refreshes rose from 82.7% to
90.8% and mean absolute timing error fell from 2.89 to 1.57 ms.
The [extra trace](results/trace/botw-np61-forest-time-a/presentation.txt)
still showed irregular intervals between presentation calls. A frame that
finished late could move the requested display time. I left this
experimental setting off. The patch applies to np60 at `f38c9ea` and
uses `debug.eden.present_us=24000`. The request can add display latency.
There was no controller-to-display latency measurement.

### Interrupted guest threads

The failed np60 launch first tried to store a value at a thread-local
offset of 0x1f8 with a zero base. The next access used 0x1f0. This is
consistent with missing thread-local storage (TLS). Reading Eden's NCE
code revealed a way to lose the pointer.

1. The scheduler loads the guest registers and the read-only TLS address.
2. A pending interrupt can make `RunThread` return before copying those
   registers into the parameters used by native guest code. A debugger
   step can also skip entry.
3. `UnlockThread` used to copy both TLS registers from the parameters
   anyway. On a new thread the old values can both be zero.

On np62, unlocking only clears the native context pointer and releases
the lock. A real guest exit already saves the writable register in
`RunThread`. The read-only register belongs to the scheduler.

The [regression test](eden/test_nce_tls.py) compiles the actual two
methods with simulated guest execution. Before the change it reproduced
a zero read-only TLS address after a pending interrupt. The new code
preserves both registers on early return and a skipped step, and retains
the guest write on both normal entry paths. These cases cover empty and
stale parameters. Run `EDEN_SRC=/path/to/patched/eden python3 -I eden/test_nce_tls.py`.
This proves the bug in isolation. The failed launch did not record the
interrupt state, so the link to that freeze remains a hypothesis.

**Device check.** The np62 build used the saved np60 settings with
no presentation time request. Two walks on one fresh launch measured
[30.01](shots/botw-np62-forest-tls-a-r1-end.png) and
[29.86](shots/botw-np62-forest-tls-a-r2-end.png) fps. Combined, 1,199
frames averaged 29.93 fps with 84.0% at two refreshes, 49.99 ms p99
and 50.01 ms maximum. The log recorded no guest fault and no early
interrupt with mismatched TLS registers. The original save matched
the backup after the run. I kept the thread fix. It applies to NCE games
and does not affect the Dynarmic backend used by Mario Kart.

## BotW timing against fixed display slots (2026-12-12)

Each test used two 20-second walks per launch in the Great Plateau
forest, the same verified save and a 1280×720 display crop. The np63
test asked Android to display each frame on a fixed 30 fps schedule.
If a frame finished up to half a period late, it could use the remaining
time in its slot. A longer stall reset the schedule. For a frame ready
early, the emulator could submit up to 8 ms before the host deadline.
The request shifts the intended display time by the amount listed below.
It can add input latency. These measurements cover presentation times only.

| Settings | Walks in fps | Pooled fps | Two refreshes | Mean error in ms | P99 ms | Max ms | ≥4 refreshes |
|---|---|---|---|---|---|---|---|
| [Previous graphics profile](shots/botw-np55-forest-pace2-r2-end.png) | 28.44 / 28.49 / 29.06 / 28.64 | **28.65** | 74.6% | 4.66 | 66.65 | 83.31 | 53 / 2294 |
| [Saved uploads and presentation](shots/botw-np60-forest-check-sleep-r2-end.png) | 29.76 / 29.98 / 29.96 / 30.01 | **29.93** | 82.7% | 2.89 | 49.99 | 66.64 | 1 / 2397 |
| [After NCE fix](shots/botw-np62-forest-tls-a-r2-end.png) | 30.01 / 29.86 | **29.93** | 84.0% | 2.67 | 49.99 | 50.01 | 0 / 1199 |
| [Moving target, 24 ms](shots/botw-np61-forest-time-a-r2-end.png) | 29.83 / 29.68 | **29.76** | 90.8% | 1.57 | 49.99 | 66.66 | 2 / 1191 |
| [Fixed slots, 24 ms](shots/botw-np63-forest-slot-a-r2-end.png) | 29.66 / 29.81 | **29.74** | 95.3% | 0.85 | 49.99 | 66.65 | 4 / 1191 |
| [Fixed slots, 12 ms](shots/botw-np63-forest-slot12-a-r2-end.png) | 29.63 / 29.36 | **29.50** | 77.4% | 3.91 | 50.00 | 83.31 | 9 / 1182 |

The [np63 patch](eden/experiments/np63.patch) applies to np62 at
`24f753f`. Use the saved BotW profile plus `Renderer.rp4_present_us=24000`
or `12000`. Both launches confirmed support for display timing and the
requested value in Eden's startup log. The test used no temporary Android
timing property. Both finished without a guest fault. The original save
and settings matched the backups on exit. To inspect the 24 ms trial,
run `python3 -I harness/frame_pacing.py 30 results/bench-botw-np63-forest-slot-a-r[12]-*.json`.

**Decision.** Leave display timing off. With 24 ms, mean absolute error
fell from 2.89 to 0.85 ms, but four frames took four refreshes or longer
in 40 seconds. The saved profile had one such frame in 80 seconds.
The 12 ms trial was slower with nine such frames. Neither trial improved
the average or established steady 30 fps. The comparison covers just one
launch per delay and does not measure input latency.

## Mario Kart at 32768 iterations (2026-12-12)

The [np64 experiment](eden/experiments/np64.patch) doubled the upper
bound on waiting for a guest mutex release hint. The test APK included
the [np63 experiment](eden/experiments/np63.patch) with timed presentation
disabled. Both patches apply to np62. Only `Cpu.rp4_guest_spins` changed
in the Mario Kart profile. The startup log reported 32,768 iterations,
uniform streaming and 1× handheld. The first three emulated cores ran
at nice −4 and the system core, GPU thread and Vulkan worker at nice 0.
The profiles and checks from the [priority test](#mario-kart-game-thread-priority-2026-12-12)
otherwise apply.

| Profile | Grand Prix races | Pooled fps | One refresh | P99 ms | Max ms | Pauses over 100 ms |
|---|---|---|---|---|---|---|
| 16,384 and higher priority | 3 | **56.80** | 95.3% | 33.33 | 416.53 | 5 |
| 32,768 and higher priority | 1 | **56.07** | 94.3% | 33.33 | 516.51 | 1 |

The [first lap](shots/mkgp-np64-wait-a-driving.png) began with twelve
karts in 50cc Grand Prix at Mario Kart Stadium. The two 30-second driving
windows averaged [55.85](shots/mkgp-np64-wait-a-r1.png) and
[56.29](shots/mkgp-np64-wait-a-end.png) fps, including the long pause.
The HUD reached lap two and the road and kart remained shaded. The CPU
reported thermal status 4 on three checks, peaking at 93.4 °C at the end.
The first two readings fell on the next sample. Android returned to
thermal status 0 after the run. Recompute with
`python3 -I harness/frame_pacing.py 60 results/bench-mkgp-np64-wait-a-r[12]-*.json`.

**Decision.** One race does not establish a slowdown. It gave no reason to
increase the bound. I restored the [16,384 profile](configs/per-game-rp4/0100152000022000.ini)
and rebuilt the saved np62 source with a newer APK version code. The native
library matched the tested np62 binary byte for byte. I checked the installed
APK hash and the Mario Kart and BotW profiles on the handheld.

## Mabe Village on np62 (2026-12-12)

The saved [Link's Awakening profile](configs/per-game-rp4/01006BB00C6F0000.ini)
already uses compute uniform streaming, deferred clears and a copy fence
wait. I tried the other BotW changes together. The first launch added
`rp4_upload_pages=8` and `rp4_fence_only=true`. The second used the saved
profile. Both used the same verified autosave copy, NCE, 1× handheld,
automatic pacing, PanVK `6g-afbc-sc10-h16` and the [same stick movements](harness/run_la_bench.sh).
The GPU stayed at 836 MHz. Each launch included two 30-second walks in
one process. Compare the [test](shots/la-np62-village-a-r1-pre.png)
and [control](shots/la-np62-control-a-r1-pre.png) starting positions.

| Settings | Walks in fps | Pooled fps | One refresh | Two refreshes | Three refreshes | P99 ms | Mean GPU load |
|---|---|---|---|---|---|---|---|
| [Two extra settings](shots/la-np62-village-a-r2-end.png) | 57.59 / 57.15 | **57.37** | 95.4% | 155 | 2 | 33.33 | 93.5% |
| [Saved profile](shots/la-np62-control-a-r2-end.png) | 58.75 / 59.39 | **59.07** | 98.4% | 55 | 1 | 33.32 | 92.2% |

The comparison counts all 3,443 test frames and 3,546 control frames.
A three-refresh frame misses two refreshes. Across the two walks the
test missed 159 refreshes, the control 57. The earlier np47 result
of 59.42 fps came from two separate launches with 31.6 and 31.7 seconds
of intervals. I excluded those samples from this comparison. Recompute
the control with `python3 -I harness/frame_pacing.py 60 results/bench-la-np62-control-a-r[12]-*.json`
and substitute `village` for `control` for the test.

**Decision.** Keep the saved profile. Both walks were faster with it.
The character, greenery, water and HUD looked consistent at the
checkpoints. I did not run a new video flicker test. Neither launch
logged a guest fault. Save and profile hashes matched after both launches.

## Paper Mario courtyard and native stores (2026-12-12)

Two older Paper Mario captures labeled as opening benchmarks recorded
the Eden user picker. The images for `pm-np47-ncefix-a` and
`pm-np47-ncefix-b` show the picker at the start of each 60 fps capture.
The new graphics trial measured the same screen at 29.98 with a frame
limit. All picker readings are excluded. Neither the full-screen menu
nor a held dialogue box can establish gameplay speed.

The [picker check](harness/pm_picker.py) recognizes the light single-user
layout on this device. It uses the backdrop, tile edge, label contrast and
a divider. It does not read the profile name. The [opening script](harness/run_pm_bench.sh)
exits with status 3 before starting a timer if it sees this layout. The
play and castle scripts can then continue with their existing button inputs.
An incomplete capture stops the measurement. I checked the detector on the
device capture, the two earlier picker images and the town and courtyard
screenshots. See the [route tests](harness/test_pm_picker.py). Other layouts,
dark themes and loading screens still require checking the images.

### NCE store correction

On both np62 launches, all 16 fault log entries identified instruction
`0x4c000900`. The log is limited to the first 16 entries per process.
The Android NDK disassembler decoded an Arm ST4 storing four vectors
of four 32-bit elements. The existing per-game `rp4_nce_gpuwrites` path
can hand an access to the interpreter when a page has GPU writes pending.
The interpreter lacked a handler for this store. Eden's data-abort
fallback advanced the program counter without performing the write.

The np65 [source](eden/rp4-tuning.diff) implements the no-writeback
multiple-structure ST4 form in the NCE interpreter. It interleaves
the four source vectors by lane and calls Eden's normal tracked memory
write. Other structure opcodes and the reserved 64-bit single-lane
form stay unhandled. The correction leaves game files
and the rendering scale unchanged.

The [test](eden/test_nce_stores.py) compiled the patched visitor and
compared its output with native ST4 instructions on an Arm64 Mac.
All 2,240 comparisons passed across the seven legal arrangements,
32 starting vector registers, two address sources and five offsets.
The checks include register wraparound, untouched surrounding bytes,
an offset crossing a 4 KiB boundary in a simulated buffer, invalid
encodings and a failed write. Page mapping and GPU synchronization
remain the responsibility of the existing memory subsystem.

On np65 no ST4 fault appeared at startup. About 243 seconds into the
same route, 16 further failed accesses appeared in the log. The
disassembler identified eight stores of lane 2 from vector 0 and
eight from vector 5. Both were 32-bit ST1 instructions without
writeback, using X8 as the destination address register.

The np66 build also handles single-lane ST1 without writeback. It decodes
the element width and byte offset, writes just that element and preserves
the registers. There are 30 legal combinations of element width and lane.
The same test compared all 30 with native Arm lane stores across 32
registers, two address sources and five destination offsets. All 9,600
cases matched. The visitor rejected all 34 reserved encodings and an
out-of-bounds write to the test buffer. To run both tests, use
`python3 -I eden/test_nce_stores.py`. The tests use a scalar reference
on machines without Arm64.

### Timing the approach separately from dialogue

I used the input sequence from [the castle route](harness/run_pm_castle.sh)
on a separate copy of the same empty save for every launch. After the
20-second wait at the picker, I used 12 presses of A with a four-second
gap after each press. I then sent ten groups of three presses with
two-second gaps and two extra seconds after each group. The first
20-second window includes the scene transition, camera movement and
arrival at the text box. The fade and camera timing vary slightly between
launches. The second window holds the same text box for another 20 seconds.
Only the first window counts toward the castle result.

All launches used stock Mali 32.1.0 with `pin-4`, NCE, `rp4_nce_gpuwrites`
and 1× handheld rendering. The np62 graphics trial used 30 fps pacing,
graphics and compute uniform streaming and eight-page upload groups.
The saved settings use automatic pacing with those three options off.
The last column counts frames that took at least four display refreshes.

| Run | FPS | Two refreshes | p99 ms | Maximum ms | ≥4 refreshes |
|---|---:|---:|---:|---:|---:|
| [Graphics trial, approach](shots/pm-np62-stream-a-castle-r1-end.png) | 29.24 | 95.0% | 66.65 | 283.23 | 8 / 585 |
| [Graphics trial, dialogue](shots/pm-np62-stream-a-castle-r2-end.png) | 29.98 | 94.2% | 49.99 | 50.00 | 0 / 600 |
| [Saved settings, approach](shots/pm-np62-control-a-castle-r1-end.png) | 29.26 | 82.6% | 83.30 | 249.91 | 13 / 586 |
| [Saved settings, dialogue](shots/pm-np62-control-a-castle-r2-end.png) | 30.01 | 94.0% | 49.98 | 66.66 | 2 / 601 |
| [ST4 on np65, approach](shots/pm-np65-control-a-castle-r1-end.png) | 29.19 | 86.1% | 83.30 | 266.57 | 8 / 584 |
| [ST4 on np65, dialogue](shots/pm-np65-control-a-castle-r2-end.png) | 30.01 | 96.3% | 49.97 | 50.00 | 0 / 601 |
| [ST4 and ST1 on np66, approach](shots/pm-np66-control-a-castle-r1-end.png) | 29.88 | 87.0% | 66.65 | 166.61 | 8 / 598 |
| [ST4 and ST1 on np66, dialogue](shots/pm-np66-control-a-castle-r2-end.png) | 29.98 | 89.5% | 49.99 | 50.00 | 0 / 600 |

The full np66 log showed no failed NCE guest instruction through the
[castle arrival](shots/pm-np66-control-a-castle-r1-end.png) and
[held dialogue](shots/pm-np66-control-a-castle-r2-end.png).
These observations cover one route. The 16-entry limit prevents
estimating how many stores failed on the earlier builds. The caller
logs failed accesses and omits successful fallbacks.

Eden also logged a separate unmapped device memory read of 12,288
bytes at the transition. It logged this error once on each of the
three launches with saved settings and 2,090 times in the np62
graphics trial. The device memory manager fills the unmapped
portions with zeros. This error predates both store handlers.
Its effect on rendering and timing is unknown.

**Decision.** Keep the two store handlers for correctness. On np66
the approach averaged **29.88 fps**, with 87.0% of frames at two
refreshes and a longest interval of 167 ms. Dialogue measured 29.98 fps.
One replay with a variable transition time cannot establish a speed gain.
The graphics trial improved the share of two-refresh frames but had a
283 ms pause and limited the picker to 30 fps. Its average on the approach
was similar to the np62 control. I kept the [saved automatic pacing
profile](configs/per-game-rp4/0100A3900C3E2000.ini). The stock driver
rendered the castle, kart and dialogue at the checkpoints. Save and
profile checks matched after each run.

## Missed refreshes in Grand Prix and the forest (2026-12-12)

The [frame pacing tool](harness/frame_pacing.py) now counts how much of
the display time late frames occupy. It rounds each Android presentation
interval to the nearest number of refreshes at 16.661 ms per refresh.
For a game targeting 60 fps, a frame held for two refreshes incurs one
extra refresh. At 30 fps the same frame arrives on time. The last column
counts only the extra refreshes in intervals exceeding 100 ms. Early
intervals are counted separately so they cannot conceal uneven pacing.
A frame that is one refresh late also counts in the total late column.

| Setting | FPS | Frames | Early | One refresh late | All late | Extra refreshes | Extra from pauses over 100 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Earlier Grand Prix profile | 51.14 | 3069 | 0 | 460 | 485 | 533 | 22 |
| Saved Grand Prix profile | 56.80 | 10226 | 0 | 450 | 482 | 580 | 61 |
| Longer wait on np64 | 56.07 | 3366 | 0 | 181 | 192 | 237 | 30 |
| Saved BotW profile | 29.93 | 2397 | 201 | 212 | 213 | 214 | 0 |
| BotW 24 ms timing test | 29.74 | 1191 | 19 | 33 | 37 | 41 | 0 |

**Mario Kart.** Across [three races](RESULTS.md#mario-kart-game-thread-priority-2026-12-12)
450 of 580 extra refreshes (77.6%) came from frames that lasted about
33 ms. Five pauses longer than 100 ms cost 61 extra refreshes (10.5%).
The other 69 came from intermediate delays. The sample durations differ.
The earlier profile recorded 460 two-refresh frames in one minute, compared
with 150 per minute on the saved profile. Removing only the five worst
pauses would still leave the game well short of 60 fps. A useful follow-up
would compare work on the CPU and GPU for consecutive 16.7 and 33.3 ms
frames using the saved priority and spin limit. The presentation data
alone cannot identify which thread held up a particular frame.

**Breath of the Wild.** In the [four forest walks](RESULTS.md#botw-forest-uploads-and-presentation-2026-12-12)
201 short intervals almost offset 214 extra refreshes. That explains how
29.93 fps can coexist with only 82.7% of frames lasting two refreshes.
The [24 ms test](RESULTS.md#botw-timing-against-fixed-display-slots-2026-12-12)
reduced both the early and late fractions but incurred four intervals of
at least four refreshes in 40 seconds. The saved settings had one such
interval in 80 seconds.

To reproduce the two main rows with the original captures, run the
following commands at the repository root.

```sh
python3 -I harness/frame_pacing.py 60 \
  results/bench-mkgp-np56-nice-[ab]-r[12]-*.json \
  results/bench-mkgp-np57-priority-a-r[12]-*.json
python3 -I harness/frame_pacing.py 30 \
  results/bench-botw-np60-forest-pair-a-r[12]-*.json \
  results/bench-botw-np60-forest-check-sleep-r[12]-*.json
```

## LEGO prologue on the saved driver (2026-12-12)

The [prologue route](harness/run_lego_bench.sh) starts at Continue.
I checked the menu image, held A six times at the previous intervals
and repeated the same sequence of forward, right and back movements
three times. Each new walk ran for 20 seconds on a separate copy of
the same save. The two older walks ran for about 24 seconds each.
The exact path through the snow varies with the timing.

Both new launches used NCE, PanVK 5m and 1× handheld rendering.
The np62 experiment set 30 fps pacing, eight-page upload groups and
a wait for the copy fence before presentation. The np66 replay used
[the original profile](configs/per-game-rp4/010073C01AF34000.ini)
with automatic pacing. Both used the existing graphics and compute
uniform streaming. The table includes all presentation intervals.

| Settings | Walks in fps | Pooled fps | Two refreshes | p99 ms | Maximum ms | ≥4 refreshes | Mean GPU load |
|---|---|---|---|---|---|---|---|
| Earlier settings on np47 | 28.06 / 28.76 | **28.42** | 86.9% | 49.99 | 50.01 | 0 / 1364 | 83.3% |
| [Pacing trial on np62](shots/lego-np62-pace-a-end.png) | 28.36 | **28.36** | 91.4% | 66.65 | 99.97 | 19 / 568 | 83.0% |
| [Saved settings on np66](shots/lego-np66-control-a-end.png) | 28.21 | **28.21** | 85.8% | 49.99 | 50.00 | 0 / 565 | 82.9% |

The [trial](shots/lego-np62-pace-a-pre.png) and
[control](shots/lego-np66-control-a-pre.png) both showed the snowy clearing
with light and dark detail. The older compressed render target
experiment lost highlight detail, so I left it disabled. The np62
trial logged one CPU thermal status 4 reading of 90.7 °C as the game
exited. Android returned to normal after the run.

The np66 log recorded 3,015 unmapped device read messages between
125.55 and 226.23 seconds into the process. Every message described
the same 64 KiB request crossing an unmapped region 7,424 bytes
from its start. The device memory manager zero-fills the unmapped
parts. The np62 trial logged none. Both runs used uniform streaming.
The logs do not identify the caller, and the checkpoints alone cannot
rule out a visual problem. This remains open. The np66 CPU and skin
thermal status readings reached 3, and returned to normal afterward.

**Decision.** Keep the saved settings. The trial had 19 frames lasting
at least four refreshes and averaged 28.36 fps. The saved settings
measured **28.21 fps** on np66. No interval on the np66
walk exceeded 50 ms. These short walks on different builds cannot
isolate the effect of each setting. The np66 log contained no NCE
guest instruction fault. I checked the restored save and profile against
their originals after both runs.

## BotW on the installed np66 build (2026-12-12)

The installed Eden RP4 APK matched the local np66 release byte for
byte. I launched Breath of the Wild 1.9.0 from a fresh app process on
a verified copy of the same Great Plateau save. Eden reported NCE,
PanVK 6g AFBC with 16 tiler heaps, 1× handheld and 30 fps pacing.
Copies by draw, compute uniform streaming, grouped uploads and the
copy fence wait were active. The [per-game profile](configs/per-game-rp4/01007EF00011E000.ini)
matched the one used for the earlier four walks.

The [first walk](shots/botw-np66-forest-final-a-r1-end.png) and
[second walk](shots/botw-np66-forest-final-a-r2-end.png) each ran for 20 seconds.
They measured **29.91 / 29.93 fps**. Across 1,198 frames, the
average was **29.92 fps** with 85.2% at two refreshes, 85 early
intervals and 92 late intervals. The 99th percentile was
49.99 ms, the maximum was 50.01 ms and
no interval took four refreshes or longer. Mean GPU load was
90.3%. CPU and skin thermal status reached 3 briefly. Android
returned to thermal status 0 after the game closed.

The checkpoints showed Link, the canopy, ground cover and HUD.
The log showed no NCE guest faults, mismatched TLS messages or
unmapped device reads. The original save and profile
matched their backups after the test. This run checks the release
with the [two new NCE store handlers](#paper-mario-courtyard-and-native-stores-2026-12-12).
It stays separate from the [four-walk 29.93 fps result](#botw-forest-uploads-and-presentation-2026-12-12).
One clean launch cannot establish long-term stability or explain
the earlier freeze on np60.

Recompute the release result with
`python3 -I harness/frame_pacing.py 30 results/bench-botw-np66-forest-final-a-r[12]-*.json`.

## Mario Kart from guest submission to the display (2026-12-12)

I replayed Mario Kart Stadium at 50cc with 12 karts using the saved
1× handheld profile on np66. The first three game threads had Android
nice −4. The mutex delay limit was 16,384 iterations. Android measured
[55.75 fps](results/bench-mkgp-np66-busy-a-r1-152635.json) in the
30 seconds between [the start](shots/mkgp-np66-busy-a-driving.png)
and [the end](shots/mkgp-np66-busy-a-end.png). I excluded this run from
the score because tracing changes the workload. The highest CPU reading
in the timing samples was 94.0 °C.

### When the slowdown occurred

I compared guest QueueBuffer timestamps to Android display timestamps
on the same device clock. Counts can differ at the edges because a buffer
submitted in one time window may appear in the next.

| Part of the 16 s trace | Guest submissions | Guest fps | Displayed frames | Display fps |
|---|---:|---:|---:|---:|
| First half | 465 | 58.13 | 464 | 58.00 |
| Second half | 403 | 50.38 | 405 | 50.63 |

The slower half already had fewer frames at the guest boundary.
Heat and race conditions varied together. The data do not separate
their contributions. In the [six seconds of scheduling data](results/trace/mkgp-np66-busy-a-r1/scheduling.txt),
Eden's second game thread averaged 1.35 ms ready to run in intervals up
to 16.667 ms, versus 3.93 ms in intervals longer than 20 ms. These waits
can overlap work elsewhere. The scheduling capture covered just 359
intervals and mostly preceded the slowdown.

### Which part of presentation took time

The [display comparison](results/trace/mkgp-np66-busy-a-r1/display.json)
matched 866 of 868 complete presentation calls. Two requests shared a
display timestamp, so both were excluded from the matching step. Android
counts the timestamp once in the full rate. The comparison required
adjacent calls and adjacent unambiguous display times. Every timing in
this table is a mean in milliseconds.

| Display refreshes | Intervals | Display interval | Between call starts | Inside call |
|---|---:|---:|---:|---:|
| One | 783 | 16.661 | 17.408 | 0.239 |
| Two | 71 | 33.323 | 25.315 | 0.234 |
| Three or more | 10 | 49.986 | 48.873 | 0.269 |

The delayed frames had a much longer gap before the queue call.
The [call duration](results/trace/mkgp-np66-busy-a-r1/presentation.txt)
barely changed. The [pipeline trace](results/trace/mkgp-np66-busy-a-r1/summary.txt)
includes guest submission and the graphics worker. The [render pass
breakdown](results/trace/mkgp-np66-busy-a-r1/passes.txt) attributed
44 of 64 pass endings per guest frame to the Maxwell method dispatcher.
The dispatcher handles several operations. This observation motivates
a controlled test of the fragment barrier option.

For a new capture, set `RP4_SF_CAPTURE` to a fresh local file for
[bench.py](harness/bench.py) and take a shorter Eden trace fully within
the timing window. The [reader](tools/edentrace/display.py) checks
coverage and order, and rejects ambiguous joins. Its matching rule
requires the first SurfaceFlinger timestamp to fall inside the host
queue call. Leave future presentation requests off for this comparison.
The raw dumps and thread lists stay local. Run
`python3 -I tools/edentrace/display.py rp4-trace.bin latency.txt`
to reproduce the report from a capture.

## Mario Kart fragment barrier comparison (2026-12-12)

The [earlier trace](#mario-kart-from-guest-submission-to-the-display-2026-12-12)
showed frequent breaks in rendering. The existing `rp4_lazy_fb` option
delays ending a render pass at a fragment barrier. A draw that samples
an active render target still closes the pass. I checked each live profile
and the Android priority of the three game threads.

All three np66 launches used Mario Kart Stadium at 50cc with 12 karts
at 1× handheld, Smart Steering, the 16,384 iteration limit and higher
game thread priority. Each row covers two 30-second samples after the
countdown with acceleration held, without tracing. The control ran between
the two trials. The device cooled before each launch.

| Race | Driving windows in fps | Combined fps | One refresh | p99 ms | Max ms | Over 100 ms | Mean GPU load |
|---|---|---:|---:|---:|---:|---:|---:|
| [Defer A](shots/mkgp-np66-fragment-a-r1.png) · [end](shots/mkgp-np66-fragment-a-end.png) | 57.12 / 57.35 | **57.24** | 95.5% | 33.33 | 83.30 | 0 | 56.0% |
| [Saved settings](shots/mkgp-np66-standard-a-r1.png) · [end](shots/mkgp-np66-standard-a-end.png) | 55.32 / 55.29 | **55.30** | 92.6% | 33.33 | 299.92 | 2 | 58.2% |
| [Defer B](shots/mkgp-np66-fragment-b-r1.png) · [end](shots/mkgp-np66-fragment-b-end.png) | 56.42 / 55.19 | **55.80** | 95.5% | 33.33 | 683.11 | 3 | 58.9% |
| Both trials | 57.12 / 57.35 / 56.42 / 55.19 | **56.52** | 95.5% | 33.33 | 683.11 | 3 | 57.4% |

The screenshots show shaded road, trackside lighting, vehicles and
the HUD. The second trial had a 683 ms pause. It also had a CPU
thermal status 4 sample at 90.6 °C, returning to 3 five seconds later.
The two events need not have the same cause.

**Decision.** Keep the [saved profile](configs/per-game-rp4/0100152000022000.ini).
Both trials had more single-refresh frames than the control. Their
combined 56.52 fps lies within the range of the [three earlier priority
races](#mario-kart-game-thread-priority-2026-12-12), which averaged
56.80 fps with 95.3% of intervals at one refresh. With only one fresh
control and the long pause, the change has no established advantage for
sustained play. All profiles were restored after the tests.
Recompute both trials with
`python3 -I harness/frame_pacing.py 60 results/bench-mkgp-np66-fragment-[ab]-r[12]-*.json`.

## Mario Kart when the lock has already changed (2026-12-12)

The saved profile waits briefly for a guest mutex release before
letting the kernel put a thread to sleep. If the owner already
released the lock, the thread can spend time waiting for the
*next* release. The [np67 experiment](eden/experiments/np67.patch)
takes a hint from the guest tag after sampling the release counter.
On a mismatch it skips the delay. The existing check under the scheduler
lock still determines ownership and whether the caller has to wait.

I used np68 with `debug.eden.mutex_probe=1`, the original Mario Kart
profile and no other temporary switches. The [np68 addition](eden/experiments/np68.patch)
only changes pacing for games with an explicit 30 fps target. The race
ran with automatic pacing. The counters logged one line per 8,192
requests on each of the first three CPU threads. I compared Android
monotonic log timestamps with the actual SurfaceFlinger timing windows.
I kept a batch only if its line and the preceding line from the same
thread were both inside that window. These are samples, and individual
lock requests have no timestamps. See [the counts](results/trace/mkgp-np68-check-a/delay.json).

| Mario Kart Stadium at 1× | FPS | Requests | Tag changed | Release hint during delay | Full delay |
|---|---:|---:|---:|---:|---:|
| [First 30 s](shots/mkgp-np68-check-a-r1.png) | 57.55 | 131,072 | 9,898 | 71,147 | 50,027 |
| [Second 30 s](shots/mkgp-np68-check-a-end.png) | 53.75 | 139,264 | 11,000 | 77,064 | 51,200 |

The early check skipped 7.73% of sampled waits, and 37.44% used the full
delay. A full delay does not prove a thread slept. The release counter
can also change for a different lock that shares its slot.

**Decision.** Keep the original wait. The race averaged **55.65 fps**,
with 92.9% at one refresh and two pauses over 100 ms. I saw the road,
kart and HUD at the [start](shots/mkgp-np68-check-a-driving.png) and
at both checkpoints. This diagnostic includes the overhead of counting
requests and does not isolate the cost of the extra read. I left the
check off and verified the restored profile and cleared test property.

## BotW and the graphics queue before each deadline (2026-12-12)

The forest scene often finishes the copy to the display image early.
Another GPU submission can be in progress when Eden wants to present
the image. Both operations share one lock. On np68 I tested taking that
lock up to 2.5 ms early, after the copy fence signaled. The game stayed
at 1× handheld with NCE, PanVK 6g AFBC h16 and its [usual settings](configs/per-game-rp4/01007EF00011E000.ini).

Each launch used the same verified Great Plateau save. The scores cover
two 20-second [walks](harness/bench_botw_plateau.sh) with no tracing.
An interval of two display refreshes is about 33.3 ms on this device.
The error column measures the mean absolute difference from that interval.

| Launch | Walks in fps | Combined fps | Two refreshes | Error in ms | p99 ms | Max ms | ≥4 refreshes |
|---|---|---|---|---|---|---|---|
| [np68 control](shots/botw-np68-forest-normal-a-r1-end.png) | 29.98 / 29.96 | **29.97** | 79.58% | 3.44 | 49.99 | 66.64 | 2 / 1200 |
| [np68, reserve 2.5 ms](shots/botw-np68-forest-early-a-r1-end.png) | 29.54 / 29.71 | **29.62** | 83.05% | 2.89 | 50.00 | 66.66 | 4 / 1186 |

### Where the time went

Each diagnostic trace ran for 10 seconds on a third walk. The
reservation moves part of the wait ahead of the usual queue marker.
To include it, I measured from the scheduled deadline to the return
from presentation. If the frame was ready late the clock started at
readiness. The first partial event sequence is excluded.

| Diagnostic | Present call in ms | Deadline to return in ms | p95 in ms | Over 3 ms | Mean overlap with submissions after deadline |
|---|---|---|---|---|---|
| [Control](results/trace/botw-np68-forest-normal-a/overlap.json) | 2.298 | 2.386 | 12.248 | 70 / 299 | 2.023 ms |
| [Reserve 2.5 ms](results/trace/botw-np68-forest-early-a/overlap.json) | 0.266 | 2.292 | 11.796 | 72 / 300 | 1.930 ms |

On the control, a submission was active at the deadline on all 70
returns delayed by more than 3 ms. In 55 cases that submission had
already been running for over 3 ms. With the reservation, 65 of 72
such submissions had started that early. The median age of the active
submission at those deadlines was 6.15 ms on the control and 6.91 ms
with the reservation. A shorter reservation would have missed most of
these submissions too. This measures overlap and timing. It does not
establish the cause of every late display frame.

To reproduce, apply the [np67](eden/experiments/np67.patch) and
[np68](eden/experiments/np68.patch) patches to np66. Leave the mutex
probe off. Set `debug.eden.reserve_us` to 0 or 2500 before starting
the game, verify the logged value, then clear it after the run.
Use `python3 -I tools/edentrace/submission_waits.py rp4-trace.bin` on
a local trace and `python3 -I harness/frame_pacing.py 30 results/bench-botw-np68-forest-early-a-r[12]-*.json`
for the corresponding untraced walks.

**Decision.** Leave the reservation off. It improved cadence in this
comparison but reduced the average by 0.35 fps and doubled the count
of frames lasting at least four refreshes. This is one launch per
setting. On the control, two CPU samples reached thermal status 4
at 92.86 °C and both fell below 4 at the following sample. With the
reservation, the CPU briefly reported status 4 at 90.75 °C just
after the scored walks. It returned to 0 at the
next sample while the skin sensor remained at status 3.

## BotW on the restored release (2026-12-12)

I rebuilt the np66 source as np69 for installation over the experimental
APK. The two release builds have identical native libraries, both before
and after stripping debug symbols. The SHA-256 digest of the packaged
`libyuzu-android.so` is
`055eec08c1cdd31d84979c14a0c8737158b33374455bf3a7ddef3a004505b273`.
The installed np69 APK matched the signed local copy.

Each launch used the same profile, test save and two 20-second forest walks.
The combined row pools all 2,399 displayed intervals from the two release
launches. It excludes the experiments, diagnostics and older np60 builds.

| Release | Walks in fps | Combined fps | One refresh | Two refreshes | Three refreshes | ≥4 refreshes |
|---|---|---|---|---|---|---|
| [np66](#botw-on-the-installed-np66-build-2026-12-12) | 29.91 / 29.93 | **29.92** | 85 | 1,021 (85.2%) | 92 | 0 |
| np69 [first](shots/botw-np69-forest-return-a-r1-end.png) and [second](shots/botw-np69-forest-return-a-r2-end.png) | 29.98 / 30.01 | **30.00** | 55 | 1,090 (90.8%) | 56 | 0 |
| Both releases | 80 s | **29.96** | 140 | 2,111 (88.0%) | 148 | 0 |

The pooled 99th percentile was 49.99 ms, with a maximum of 50.01 ms
and mean absolute timing error of 2.01 ms. These results show the
variation between launches of the same native code. The np69 first
walk had 49 three-refresh intervals and the second had seven.
Both walks together averaged 90.3% GPU load.

On a separate walk I matched [all 300 calls to the display](results/trace/botw-np69-forest-return-a/display.json)
in a 10-second trace. The five three-refresh intervals followed
presentation calls that started 33.36 ms apart on average. The
calls took 9.11 ms on average, including the queue lock. For
the 289 two-refresh intervals the equivalent figures were 33.33 ms
and 1.10 ms. The game queued 150 frames in each half of the trace.
That places a possible source of unevenness between starting
presentation and delivering a frame to Android. The small sample
does not explain every hitch.

During that separate diagnostic, two CPU samples reached thermal
status 4. Both returned to 0 at the next sample. Android reported
overall status 0 when the game closed. The screenshots showed the
terrain, foliage, character and HUD. I saw no guest fault or unmapped
device read in any of the three new launches. After the tests the
original save and profile matched their backups.

**Decision.** Keep the release, with no queue reservation. The average
comes close to 30 fps but 288 of 2,399 intervals missed the expected
cadence. This route alone cannot establish stability elsewhere.

```sh
python3 -I harness/frame_pacing.py 30 \
  results/bench-botw-np66-forest-final-a-r[12]-*.json \
  results/bench-botw-np69-forest-return-a-r[12]-*.json
```

## BotW and the physical display refresh (2026-12-12)

The panel reported a nominal 16,666,667 ns period. The [first](results/trace/botw-np69-forest-return-a/refresh-r1.json)
and [second](results/trace/botw-np69-forest-return-a/refresh-r2.json)
np69 walks measured 16,661,240 and 16,661,253 ns respectively.
Over 600 frames the emulator's 33,333,333 ns interval shifts its place
in the display cycle by about **6.5 ms**. The first walk had 49 long
frames and the second had seven. They started at different points in
that cycle. GPU workload and queue delays also varied.

The [np70 experiment](eden/experiments/np70.patch) used a separate
timestamp from the Retroid after loading the save. I took the latest 60
completed display times from the game layer via SurfaceFlinger. With
`T = 16,661,245 ns`, unwrap each time relative to the latest time,
rounding the difference to the nearest multiple of T. Add the median
residual and 1.8 ms to the latest time, then take the remainder modulo T.
I supplied this value in `debug.eden.phase_ns` and verified it in the
running emulator. Eden paced to two measured refreshes, with a reset
after a delay exceeding one refresh. The queue stayed free during
the wait. The setting applies only after a completed copy fence at
the 30 fps target.

| Forest walks at 1× | Walks in fps | Pooled fps | Two refreshes | Mean error in ms | ≥4 refreshes |
|---|---|---|---|---|---|
| [Release](#botw-on-the-restored-release-2026-12-12) | 29.91 / 29.93 / 29.98 / 30.01 | **29.96** | 88.0% | 2.01 | 0 / 2399 |
| [Aligned A](shots/botw-np70-forest-physical-a-r2-end.png) | 29.96 / 29.86 | **29.91** | 96.2% | 0.65 | 0 / 1198 |
| [Aligned B](shots/botw-np70-forest-physical-b-r2-end.png) | 29.71 / 29.98 | **29.85** | 95.1% | 0.86 | 2 / 1195 |
| Both aligned launches | 80 s | **29.88** | 95.6% | 0.75 | 2 / 2393 |

Both launches improved cadence. Timing from the request to display
also changed. Its median was 23.2 and 27.2 ms on np69, and 29.8 to
31.3 ms in the four np70 walks. This can affect responsiveness.
It does not measure input latency. The [additional trace](results/trace/botw-np70-forest-physical-a/display.json)
matched all 300 presentations and showed 297 of 299 intervals at two
refreshes. This trace is excluded from the scores above.

**Decision.** Keep the USB-assisted method experimental. The average fell
and two frames took four refreshes. Both launches used verified save
copies. The original save and profile matched their backups after each
test. No guest faults or unmapped device reads appeared in the logs.

Recompute with `python3 -I harness/frame_pacing.py 30 results/bench-botw-np70-forest-physical-[ab]-r[12]-*.json`.
Use `python3 -I tools/edentrace/refresh.py score.json latency.txt` for
the corresponding private SurfaceFlinger capture. It verifies the
window against the score and estimates the physical period from
elapsed time and the number of whole refreshes.

## BotW with timing from Vulkan (2026-12-12)

The [previous trial](#botw-and-the-physical-display-refresh-2026-12-12)
supplied the first display timestamp over USB. In np71 Eden reads
[previous presentation times](https://docs.vulkan.org/refpages/latest/refpages/source/vkGetPastPresentationTimingGOOGLE.html)
on the Retroid. It collects a short history without requesting a
future presentation time. Two recent timestamps must be an integral
number of panel refreshes apart to within 0.25 ms. Once calibrated,
the emulator stops asking for timestamps. It samples again after a
long pause. It falls back to normal pacing if the extension is missing
or if no usable timestamps arrive within 96 frames.

The offset is the time from a physical refresh to the planned start of
the queue call. An earlier call gives more room for competing GPU work
to finish. The scheduler keeps the same timing across a delay of up to
one 30 fps frame. The np70 trial reset after a delay of one 60 Hz
refresh. Both use a measured refresh period of 16,661,245 ns.

Each row below covers two 20-second walks from the same verified save.
All used 1× handheld resolution, NCE, the fence wait and PanVK 6g AFBC h16.
The device cooled before each launch. The final column gives the median
time in each walk between the SurfaceFlinger request timestamp and
display. This measures only part of the delay after controller input.

| Offset | Walks in fps | Pooled fps | Two refreshes | Mean error in ms | Max ms | ≥4 refreshes | Request to display in ms |
|---|---|---|---|---|---|---|---|
| [np69 release](shots/botw-np69-forest-return-a-r2-end.png) | 29.98 / 30.01 | **30.00** | 90.8% | 1.55 | 50.01 | 0 | 23.18 / 27.15 |
| [1.8 ms](shots/botw-np71-forest-feedback-a-r2-end.png) | 29.91 / 29.88 | **29.90** | 92.7% | 1.27 | 83.30 | 2 | 30.17 / 30.40 |
| [3.4 ms](shots/botw-np71-forest-offset-a-r2-end.png) | 29.86 / 29.89 | **29.87** | 92.5% | 1.30 | 66.65 | 3 | 29.70 / 29.67 |
| [1.05 ms](shots/botw-np71-forest-margin-a-r2-end.png) | 29.81 / 29.93 | **29.87** | 92.1% | 1.36 | 83.31 | 2 | 31.44 / 31.93 |
| [Alignment off on np71](shots/botw-np71-forest-native-a-r1-end.png) | 30.01 / 29.96 | **29.98** | 86.8% | 2.23 | 66.65 | 2 | 22.82 / 19.45 |

Eden reported a calibration after eight frames in each launch with
a nonzero offset. The control log showed zero and no calibration. The median difference from the phase measured in
SurfaceFlinger over each scored walk was within 0.03 ms. The 1.8 ms
[extra diagnostic](results/trace/botw-np71-forest-feedback-a/display.json)
matched all 299 presentation calls to the display. It is excluded
from the scores.

The three offsets gave a combined **29.88 fps** across six walks.
Of 3,590 intervals, 92.4% lasted two refreshes and seven lasted four or
more. Mean absolute error was 1.31 ms. The [two release launches](#botw-on-the-restored-release-2026-12-12)
averaged 29.96 fps with 88.0% at two refreshes, 2.01 ms mean error
and no four-refresh frames. Only one launch per offset was tested.
The difference between the 1.8 ms result and the earlier USB-assisted
trials could reflect ordinary variation or how the two builds handle
late frames. The sample does not isolate these causes.

To repeat, use the [np71 test patch](eden/experiments/np71.patch)
on the np69 source and set `Renderer.rp4_phase_us` to 1800, 3400 or
1050 for this game. Zero leaves timing unchanged. The setting also
requires the copy fence wait, no render semaphore and 30 fps pacing.
Use `python3 -I harness/frame_pacing.py 30 results/bench-botw-np71-forest-{feedback,offset,margin}-a-r[12]-*.json` for the six walks.

**Decision.** Keep regular pacing. The same APK with the setting disabled
had a higher average and shorter median waits in both walks. The
improvement in cadence with alignment came with lower throughput and
a longer interval from request to display. The control also had two
four-refresh intervals. The test does not establish a difference in the
frequency of long stalls. The screenshots showed foliage, terrain and
HUD, with lighting changes between walks. No guest fault or unmapped
device read appeared in any of the four launches. The original save
and profile matched their backups after each launch.

## Release after the timing tests (2026-12-12)

Eden RP4 np72 is installed. Its packaged native library has the same
[SHA-256 digest as np66 and np69](#botw-on-the-restored-release-2026-12-12).
It uses the same emulator source patch. The four experimental patches
reproduce the tested edits when applied to copies of the release files.
The installed APK matched the local signed np72 file. The five checked
game profiles matched the repository. Save hashes matched the backups
for Breath of the Wild, Link’s Awakening, Paper Mario and LEGO Horizon
Adventures. The benchmark lock and temporary properties were clear.
Both emulators were closed and the handheld was asleep. The dashboard
uses the four measured walks on np66 and np69. Rebuilding the same
code does not count as another gameplay sample.

## CPU scheduling later in Mario Kart Stadium (2026-12-12)

The previous scheduler trace mostly covered the faster part of a race.
This time I started Android tracing about ten seconds into the driving
window. The [Grand Prix](shots/mkgp-np72-late-a-start.png) used 50cc,
12 karts, Smart Steering and the saved 1× handheld profile on np72.
The game threads ran at nice −4 and all three shared CPUs 4–7 with the
GPU and Vulkan threads. The [30 seconds](results/bench-mkgp-np72-late-a-r1-163215.json)
between [the start](shots/mkgp-np72-late-a-driving.png) and [the end](shots/mkgp-np72-late-a-end.png)
averaged 54.79 fps with tracing. I excluded that run from the release score.
GPU load averaged 54.2% and the highest sampled CPU temperature was about 93 °C.

In the [16-second comparison](results/trace/mkgp-np72-late-a-r1/display.json),
both the guest and the display measured 55.76 fps in the first half and
52.51 fps in the second. The queue calls for one-refresh intervals took
0.242 ms on average, compared to 0.239 ms for two-refresh intervals.

### Game threads waiting for a CPU

The nine seconds of [scheduler data](results/trace/mkgp-np72-late-a-r1/scheduling.txt)
covered 479 complete guest intervals. Fast intervals lasted up to 16.667 ms,
slow intervals exceeded 20 ms. The ready columns measure mean time from a
wakeup or preemption to the next dispatch in that group.

| Thread | Ready in 146 fast frames | Ready in 123 slow frames | Complete wakeups | Woken within 50 µs of switch out | Vulkan worker share of ready time |
|---|---|---|---|---|---|
| CPUCore_0 | 1.01 ms | 2.03 ms | 17,217 | 12,074 | 17.1% |
| CPUCore_1 | 1.51 ms | 4.40 ms | 19,004 | 10,756 | 14.5% |
| CPUCore_2 | 2.05 ms | 3.76 ms | 18,247 | 9,483 | 23.6% |

The final three columns come from the [dispatch report](results/trace/mkgp-np72-late-a-r1/dispatch.json).
These use complete events across the full scheduling trace. A wakeup
requires a preceding switch out, a wake request and a later dispatch.
The last column counts how often the Vulkan worker was running on the
CPU that **eventually** took the game thread, weighted by the time it
spent there during each delay. It includes preemptions. The game thread
might initially have been waiting for a different CPU, and the same
time can count toward several threads. This is evidence of scheduling
overlap. It cannot predict the gain from moving the worker.

The two changes worth testing separately are giving the Vulkan worker
different CPUs and briefly checking for a pending interrupt before an
idle game thread goes to sleep. Fast wakeups can also come from other
locks. To regenerate the report locally, run
`python3 -I tools/edentrace/dispatch.py comm sched.z`. Keep the raw files
private.

## Mario Kart worker placement and idle waits (2026-12-12)

The [later part of the lap](#cpu-scheduling-later-in-mario-kart-stadium-2026-12-12)
had thousands of short sleeps on the game threads. I tested two ways
to reduce the time they spent waiting to run. I moved the Vulkan worker
off the four performance cores in one race. In a separate test I gave
each of the three game threads a short time to check for an interrupt
before sleeping. The original interrupt check under the lock still
runs. The saved guest mutex limit of 16,384 iterations and game thread
priority of −4 stayed in effect throughout.

Each row covers two 30-second driving samples from one fresh launch
in Mario Kart Stadium, 50cc, with 12 karts at 1× handheld resolution.
The countdown ended before timing started. Screenshots separate
the samples. I checked allowed CPUs and priority before the first
sample and after the second, and checked the idle time in Eden’s log.
Every long interval counts toward the average.

| Trial | 30 s windows in fps | Combined fps | One refresh | p99 ms | Longest ms | Over 100 ms | Mean GPU load |
|---|---|---|---|---|---|---|---|
| [Worker on CPUs 0–3](shots/mkgp-np73-efficiency-a-end.png) | 54.82 / 53.95 | **54.39** | 89.7% | 33.33 | 49.98 | 0 | 55.7% |
| [Control on CPUs 4–7](shots/mkgp-np73-regular-a-end.png) | 56.75 / 54.95 | **55.85** | 93.6% | 33.33 | 233.26 | 3 | 55.7% |
| [32 µs, first race](shots/mkgp-np73-idle-32-a-end.png) | 58.72 / 58.59 | **58.65** | 98.3% | 33.32 | 149.95 | 1 | 59.5% |
| [32 µs, repeat](shots/mkgp-np73-idle-32-b-end.png) | 58.95 / 59.42 | **59.19** | 98.7% | 33.32 | 49.99 | 0 | 59.6% |

Both 32 µs races together averaged **58.92 fps**. 6,968 of 7,072
frames lasted one refresh (98.53%). Of the 104 frames that took longer,
91 lasted two refreshes. The only pause above 100 ms lasted 150 ms.
The previous [three races with priority alone](#mario-kart-game-thread-priority-2026-12-12)
averaged 56.80 fps with 95.3% at one refresh. The control on this build
ran below that average. Race traffic varies between launches.

Both tests with the short wait retained the Vulkan worker on CPUs 4–7.
The HUD, track, kart and lighting were visible at the start and after
both samples. Android reported CPU status 4 once at 91.4 °C on the
repeat and status 3 at the next five-second check. The peak skin sensor
reading was 52.5 °C. Both tests started with CPU and skin status 0.
I am keeping the usual worker placement and testing the short wait
as an option for Mario Kart only. This result covers the first minute
of driving in each race. It cannot establish performance through a cup.

The [np73 patch](eden/experiments/np73.patch) applies to the np72 source.
Set just one of `debug.eden.worker_mask=15` or `debug.eden.idle_us=32`
before launch. Clear both after testing. With a worker mask the thread
name changes so PanVK leaves its placement alone. Reproduce the pooled
measurement with `python3 -I harness/frame_pacing.py 60 results/bench-mkgp-np73-idle-32-?-r[12]-*.json`.

## BotW in Kakariko Village (2026-12-12)

The road facing Impa’s house averaged **26.40 fps** at 1× handheld resolution.
That is 3.56 fps below the [Great Plateau forest](#botw-on-the-restored-release-2026-12-12).
Both runs started from the same place in the rain. The second launch
had no visible shader counter in the [first screenshot](shots/botw-np74-village-warm-a-loaded.png).
The [first visit](shots/botw-np74-village-first-loaded.png) showed 54 shaders
building at that point. Timing began about 16 seconds later. These measurements
exclude the loading screen and the initial burst of shader compilation.

| Kakariko walk | Two 20 s samples in fps | Pooled fps | Two refreshes | p99 ms | Max ms | Over 100 ms | Mean GPU load |
|---|---|---|---|---|---|---|---|
| [First visit](shots/botw-np74-village-first-r1-pre.png) | 26.26 / 26.51 | **26.39** | 69.9% | 66.65 | 116.61 | 1 | 88.9% |
| [Fresh launch](shots/botw-np74-village-warm-a-r2-end.png) | 26.36 / 26.44 | **26.40** | 71.2% | 66.65 | 183.28 | 1 | 88.8% |
| Combined | 80 seconds | **26.40** | 70.6% | 66.65 | 183.28 | 2 | 88.8% |

Of 2,114 intervals, 64 lasted one refresh, 1,492 lasted two, 494 lasted
three and 64 lasted at least four. The GPU clock samples stayed at
836 MHz. The repeat confirms the slowdown persists after the first visit.
The clock and load alone cannot tell us how much of each frame is spent
waiting on graphics work. I’ve made this road the reference for BotW.
The forest remains a separate comparison.

### How to repeat the village walk

The available saves were still on the Great Plateau. I used a disposable
copy of the forest test data. In its two recent outdoor autosaves I changed
only the saved position and the [paraglider flag](https://zeldamods.org/wiki/The_Great_Plateau_barrier).
The starting point was just above a path in the
[map data for G-5](https://github.com/MrCheeze/botw-tools/blob/master/mubin/G-5_Static.xml)
at X 1818.58, Y 219.00, Z 985.00. The game made its own autosave labeled
Kakariko at Y 218.40. Story and NPC state may differ from an ordinary
visit later in the game. I kept both test checkpoints private. The original
save and game profile matched their backups after each session.

On a save already in the village, start on the road in front of the
[gate](shots/botw-np74-village-warm-a-r1-pre.png), keep the steps centered
and use the same [left-stick sequence](harness/bench_botw_plateau.sh)
as the forest test twice. Check both screenshots for the HUD and any dialogue.
The NPCs, weather and shadows change while Link moves. I verified Eden RP4
np74, NCE, 1× handheld, PanVK 6g AFBC h16, 30 fps pacing, eight-page
uploads and the copy fence. Mario Kart’s idle wait stayed at zero.
Neither launch logged a guest fault or an unmapped device read.

Run `python3 -I harness/frame_pacing.py 30 results/bench-botw-np74-village-{first,warm-a}-r[12]-*.json`
to reproduce the pooled score.

## BotW facing down the Kakariko road (2026-12-12)

I reloaded the [Kakariko Village autosave](shots/botw-np74-shops-a-choose.png)
that the game had made [in front of Impa’s house](#botw-in-kakariko-village-2026-12-12).
From the same patch of road, I turned around to put the tree, villagers,
fire and shops in view. The [first camera turn](shots/botw-np74-shops-a-turn3.png)
and the [repeat](shots/botw-np74-shops-b-turn3.png) ended slightly
apart. The villager positions, light and weather also vary. Each score
includes two 20-second walks after the turn. The camera movement itself
is outside the timing window.

| Route | 20 s samples in fps | Pooled fps | Two refreshes | p99 ms | Longest ms | Over 100 ms | Mean GPU load |
|---|---|---|---|---|---|---|---|
| [Facing the gate](shots/botw-np74-village-warm-a-r1-pre.png) | 26.26 / 26.51 / 26.36 / 26.44 | **26.40** | 70.6% | 66.65 | 183.28 | 2 | 88.8% |
| [Facing the road, A](shots/botw-np74-shops-a-r1-pre.png) | 25.19 / 24.69 | **24.94** | 59.7% | 66.65 | 83.31 | 0 | 89.8% |
| [Facing the road, B](shots/botw-np74-shops-b-r1-pre.png) | 24.97 / 24.99 | **24.98** | 59.8% | 66.65 | 99.98 | 0 | 90.8% |
| Road, combined | 80 seconds | **24.96** | 59.8% | 66.65 | 99.98 | 0 | 90.3% |

The road is the new stress test for this game. Of the 1,998 intervals,
20 lasted one refresh, 1,194 lasted two, 744 lasted three and 40 lasted
at least four. A steady 30 fps requires almost every interval to last
two refreshes. Eliminating the rare long pauses alone would leave
most of the missed refreshes in place. The road averaged 1.44 fps less
than the gate and 5.00 fps less than the Great Plateau forest.

Both launches used the [saved profile](configs/per-game-rp4/01007EF00011E000.ini)
on np74, with no temporary graphics overrides. NPCs, the fire, trees,
buildings, shadows and HUD were visible in the captures. Neither launch
logged a guest fault or unmapped device read. After each test, the
original save and profile matched the backups. The two views share
the same early story state. This is a repeatable stress test for the
device. It does not represent a full story playthrough.

To repeat, load the village road checkpoint on a test copy, face the gate
and run `bash harness/bench_botw_kakariko.sh <new-label> road` with the
device reserved. Use `gate` to keep the starting view. The
[script](harness/bench_botw_kakariko.sh) reproduces the controller sequence
from the second run. The first turn sequence used the same three
right-stick holds with manual screenshot checks in between. Compare
the first and last images for a matching camera angle before pooling.
For the two road runs, use
`python3 -I harness/frame_pacing.py 30 results/bench-botw-np74-shops-?-r[12]-*.json`.

## Mario Kart per-game idle wait over 90 seconds (2026-12-12)

In np74 the [earlier experiment](#mario-kart-worker-placement-and-idle-waits-2026-12-12)
became a per-game option, `[Cpu] rp4_idle_us`. When a game thread has
no work left, Eden can briefly check for an interrupt before putting the
host thread to sleep. It still verifies the interrupt flag under the same
lock. When disabled, this adds no polling. The guest mutex delay, game thread
priority and Vulkan worker placement stayed the same in both np74 tests.

### Comparing equal durations

These results cover the first two 30-second driving windows from each
launch of Mario Kart Stadium at 50cc with 12 karts. The 32 µs group uses
two launches with the Android test property on np73 and one with the
per-game setting on np74. The [previous setting](#mario-kart-game-thread-priority-2026-12-12)
also covers three launches. These tests were not randomized. The CPU
figures are the mean and peak of the samples in the benchmark JSON.
The last column counts those above 90 °C.

| Setting | Samples in fps | Combined fps | One refresh | Max ms | Over 100 ms | CPU °C | Above 90 °C |
|---|---|---|---|---|---|---|---|
| Previous priority setting | 57.79 / 56.25 / 55.62 / 57.12 / 57.22 / 56.79 | **56.80** | 95.3% | 416.53 | 5 | 85.6 / 93.2 | 9 of 186 |
| np73 control | 56.75 / 54.95 | **55.85** | 93.6% | 233.26 | 3 | 83.1 / 87.7 | 0 of 62 |
| 32 µs | 58.72 / 58.59 / 58.95 / 59.42 / 58.25 / 56.99 | **58.49** | 98.0% | 216.60 | 5 | 85.4 / 92.7 | 10 of 184 |

The change from 56.80 to 58.49 fps includes every hitch. With the
32 µs setting, 215 of 10,530 frames missed one or more refreshes.
The number of pauses longer than 100 ms stayed at five, and the
longest fell from 417 to 217 ms.

### Longer drives on np74

I planned three 30-second driving windows on each launch, with
screenshot checks in between. The 32 µs run reached the third window
on lap two. The 18 µs run stopped early. All measurements used 1× handheld scale and the same driver.
The benchmark sampled CPU temperatures about once a second. Separately,
the Android thermal monitor reported CPU status 4 on three checks in
the 32 µs drive. All three returned to status 3 by the next check
five seconds later. The last completed window averaged 59.39 fps with no pauses
above 100 ms. It also contained the hottest reading, 94.8 °C.
The skin sensor peaked at 53.84 °C.

| Per-game wait | Samples in fps | Combined fps | One refresh | Max ms | Over 100 ms | CPU °C | Above 90 °C |
|---|---|---|---|---|---|---|---|
| [32 µs](shots/mkgp-np74-idle-32-a-end.png) | 58.25 / 56.99 / 59.39 | **58.21** | 97.5% | 216.60 | 4 | 87.1 / 94.8 | 16 of 91 |

The [first](shots/mkgp-np74-idle-32-a-r1.png) and [second](shots/mkgp-np74-idle-32-a-r2.png)
samples together averaged 57.62 fps. The full 90 seconds reached 97.5%
at one refresh. The kart, track markings, lighting, reflections and
HUD appeared intact in the stills. I did not check an entire cup.

The 18 µs trial averaged 58.62 fps across its first two samples with no
pause above 100 ms. The third was interrupted when the CPU sensor
reported status 4 at 90.40 and 90.27 °C on consecutive checks. The
test harness sent the app to the background and discarded the unfinished
sample. I excluded the run from the comparison. See the five-second
monitor records for [32 µs](results/trace/mkgp-np74-idle-32-a/temperatures.csv)
and [18 µs](results/trace/mkgp-np74-idle-18-a/temperatures.csv). The
seconds column starts with the first monitor reading on each launch.

**Decision.** Keep the [saved profile](configs/per-game-rp4/0100152000022000.ini)
at the earlier priority and guest mutex settings. The 32 µs trial
improved first-minute cadence, but the hotter final stretch and the
stop on the shorter setting leave sustained play unverified. The older
profile also had brief high CPU temperatures. These runs cannot assign
the heat to a single setting. The tests made no changes to system cooling
or thermal controls. Android reported normal CPU and skin status after
the app closed and cooled down.

To reproduce the 58.49 fps comparison, run
`python3 -I harness/frame_pacing.py 60 results/bench-mkgp-{np73-idle-32-a,np73-idle-32-b,np74-idle-32-a}-r[12]-*.json`.
Use `results/bench-mkgp-np74-idle-32-a-r[123]-*.json` for all 90 seconds.
The [np74 source](eden/rp4-tuning.diff) uses the regular Vulkan worker
and removes both temporary Android properties and trace events from
np73. The idle budget defaults to zero for every game.

## Where Kakariko loses frames (2026-12-12)

I repeated the [main-road walk](shots/botw-np74-shops-diagnostic-trace-pre.png)
on np74 with timing enabled. This 20-second walk averaged 25.15 fps.
It is separate from the scored walks. Eden recorded 16 seconds of events
and PanVK recorded about three seconds of GPU jobs during that window.

**The frame rate is already low before presentation.** Over the 16 seconds,
the game [queued 403 frames](results/trace/botw-np74-shops-diagnostic/summary.txt),
about 25.2 per second. All 402 Vulkan presentation calls matched a
[frame displayed by Android](results/trace/botw-np74-shops-diagnostic/display.json).
The [mean interval between calls](results/trace/botw-np74-shops-diagnostic/presentation.txt)
was 39.78 ms. Calling the presentation function, including waiting
for its mutex, took 1.27 ms on average. The corresponding
[forest timings](results/trace/botw-np69-forest-return-a/presentation.txt)
were 33.33 and 1.29 ms. Adjusting when Android shows an already finished
frame cannot supply the missing frames. The game may still be waiting on
work from earlier frames.

The [display log](results/trace/botw-np74-shops-diagnostic/crop.txt)
shows a 1280×720 crop of a larger image. The game also used 1024×576 and
512×288 scene buffers. Eden reported 1× handheld scale, 30 fps pacing
and NCE throughout. Neither comparing the crop nor counting render passes
establishes that every element is rendered at 720p internally.

| Per guest frame | [Forest on np69](results/trace/botw-np69-forest-return-a/passes.txt) | [Village road on np74](results/trace/botw-np74-shops-diagnostic/passes.txt) |
|---|---|---|
| Render passes | 227.4 | 285.4 |
| Passes ending at RecordShaderReadBarrier | 43.68 | 78.95 |
| Next target 8×8 after that barrier | 17.25 | 34.80 |
| Next target 16×8 after that barrier | 16.62 | 35.18 |
| Passes ending at DispatchCompute | 6.39 | 13.02 |
| Consecutive passes with the same framebuffer and dimensions | 23.18 | 33.98 |

Two small target sizes accounted for about 36 of the 58 additional passes
per frame. A pass of that size can be very short. This count cannot tell
us what fraction of the GPU time the passes used. The traces cover
different scenes and launches. The three-second driver trace also adds
overhead. To reproduce the size breakdown, run
`python3 -I tools/edentrace/renderpasses.py <trace-directory> <matching-library> --following`.
The report matches the next begin and area on the same recording thread.
An intervening begin without an area prevents attributing its predecessor
to the next complete pass.

The [GPU queue trace](results/trace/botw-np74-shops-diagnostic/queues.txt)
estimates 1,494 ms waiting for dependencies on the fragment job slot
over three seconds and just 3 ms waiting for new submissions. The
[call sites](results/trace/botw-np74-shops-diagnostic/stacks.txt) include
starting render passes, buffer copies and downloads from images.
These waits overlap work on other job slots. They cannot be added
together to predict a speedup. Use the measured times in the trace
report. The per-frame columns marked 50 or 60 fps assume reference rates.

### Does drawing the copies still help here?

I disabled `rp4_drawcopy` on a separate copy of the same Kakariko
checkpoint. This routes eligible image copies back to the regular
transfer path. The first validation script expected a modified value
marker. Eden logged the game-specific default instead. I stopped that
launch before gameplay and checked both the recorded value and the
selected configuration on the retry. The retry used the same driver,
1× handheld mode, NCE and 30 fps pacing. Tracing was off.

| Image copy method | Walks in fps | Pooled fps | Two refreshes | p99 ms | Mean GPU load |
|---|---|---|---|---|---|
| [Draws enabled](shots/botw-np74-shops-b-r1-pre.png) | 25.19 / 24.69 / 24.97 / 24.99 | **24.96** | 59.8% | 66.65 | 90.3% |
| [Regular transfers](shots/botw-np74-shops-transfer-b-r1-pre.png) | 23.05 / 23.02 | **23.03** | 41.8% | 83.30 | 90.3% |

**Keep drawing eligible copies.** The transfer trial averaged 1.93 fps
less and missed the intended frame interval more often. It had only
one launch, and the camera turned a little less with the same inputs.
The result is consistent with the [previous forest comparison](#botw-image-copies-on-the-great-plateau-2026-12-12).
It does not establish the cost of a particular copy or a single barrier.
The next question is which of the small copies share read dependencies.
The road and forest tests both suggest preserving the draw path when
investigating that question.

The original save and both game profiles matched the verified copies
after the diagnostic and the transfer test. No guest fault or
unmapped device read appeared in either log. The temporary settings
were cleared. The separate RP4 app remains on np74 with the idle wait
off. The last device check found both emulators closed and the screen
asleep.

## Kakariko cube faces (2026-12-12)

In the [earlier road trace](#where-kakariko-loses-frames-2026-12-12),
Eden was spending extra passes on 8×8 and 16×8 targets. A first probe
on np75 recorded every texture view and filled the trace buffer after
eight complete guest intervals. I used those events only to identify
which images to check. The measurements below come from two new,
unsaturated 14-second traces on the same np76 build.

The game writes six faces of a cube texture at a time. It specifies
16×8 storage for each face but clips the draw to 8×8. These 32-bit pixels
fit in a 64-byte row for either width. Eden was keeping both a separate
padded render target and a smaller mip level in the cube. It copied
the 8×8 pixels out of the cube before the draw and back afterwards.

The [experiment](eden/experiments/np76.patch) checks that all six
addresses identify distinct layers of one existing 8×8 mip, in order.
When they match, the six attachments point directly at the corresponding
faces. This preserves all six writes and the original sampled image
dimensions. Other assignments keep the existing render path.

| Count per complete guest interval | [Off](results/trace/botw-np76-shops-cubebase/cube.json) | [On](results/trace/botw-np76-shops-cubetrace/cube.json) |
|---|---|---|
| Complete intervals in trace | 349 | 358 |
| Direct groups of six | 0 | 5 |
| 8×8 copies between images with base width 16 | 60 | 0 |
| All 8×8 B10G11R11 copies done by drawing | 76.23 | 15.94 |
| All render passes | [288.37](results/trace/botw-np76-shops-cubebase/passes.txt) | [227.10](results/trace/botw-np76-shops-cubetrace/passes.txt) |
| Passes ending at RecordShaderReadBarrier | 79.03 | 19.77 |

The number of matching groups was 1,790 out of 2,148 lookups. All
of them were mip level 1. Each group avoids six copies in each direction.
Other copies remain. The runs used separate launches and the same
[road controls](harness/bench_botw_kakariko.sh) on a private test save.
The 20-second walks, with tracing enabled during part of each walk,
averaged [25.64 fps with direct rendering](results/bench-botw-np76-shops-cubetrace-trace-174849.json)
and [25.00 fps on the control](results/bench-botw-np76-shops-cubebase-trace-175204.json),
in that order. The control started under a moving shadow. The
[control finish](shots/botw-np76-shops-cubebase-trace-end.png) and
[direct finish](shots/botw-np76-shops-cubetrace-trace-end.png) show a
similar view, with slightly different angles and NPC positions.
These timings are diagnostic only. The original save and profile
matched their backups after each run.

To repeat the trace, apply the np76 patch to the np74 sources.
Set `debug.eden.cube_rt` to 0 or 1 before starting the RP4 app.
Use the [trace reader](tools/edentrace/cube_trace.py) on the resulting
`rp4-trace.bin`. Events 90 and 91 record lookups and matches. Event 92
records the widths of the two images for each eligible 8×8 copy.
Count events from the first QueueBuffer timestamp up to, but excluding,
the last. The reader rejects a full buffer.

## Kakariko main road with direct rendering (2026-12-12)

**25.61 fps with direct rendering, 24.88 without.** The
[BotW profile](configs/per-game-rp4/01007EF00011E000.ini) keeps
`rp4_cube_rt=true`. The gain was 0.73 fps across the two pairs.
66.0% of frames arrived on the intended two-refresh interval,
up 6.4 percentage points. The mean absolute timing error fell from
7.21 to 6.00 ms. The slowest 1% still took about 67 ms or more.

| np77 launch | Two 20 s walks in fps | Pooled fps | Two refreshes | p99 ms | Max ms | Over 100 ms | GPU load |
|---|---|---|---|---|---|---|---|
| [Direct A](shots/botw-np77-shops-direct-a-r1-pre.png) | 25.49 / 25.29 | **25.39** | 64.6% | 66.64 | 83.31 | 0 | 90.1% |
| [Control A](shots/botw-np77-shops-control-a-r1-pre.png) | 25.19 / 24.95 | **25.07** | 61.0% | 66.64 | 83.32 | 0 | 91.1% |
| [Direct B](shots/botw-np77-shops-direct-b-r1-pre.png) | 25.97 / 25.72 | **25.84** | 67.4% | 66.64 | 83.30 | 0 | 90.4% |
| [Control B](shots/botw-np77-shops-control-b-r1-pre.png) | 24.79 / 24.59 | **24.69** | 58.2% | 66.66 | 99.98 | 0 | 91.7% |
| Control combined | 80 s | **24.88** | 59.6% | 66.65 | 99.98 | 0 | 91.3% |
| Direct combined | 80 s | **25.61** | 66.0% | 66.64 | 83.31 | 0 | 90.2% |

The scene needs 39.05 ms per frame on average. A steady 30 fps
allows 33.33 ms. The change saved about 1.15 ms, leaving a
5.71 ms gap. Of 2,051 intervals on the new path, 17 lasted
one refresh, 1,354 lasted two, 643 lasted three and
37 lasted at least four. Both pairs improved in average frame
rate and in the share of frames on time.

### What the measurements cover

Each launch used the same [private copy of a Kakariko autosave](#botw-in-kakariko-village-2026-12-12)
and [the same turns and walks](harness/bench_botw_kakariko.sh).
The game ran on Eden RP4 np77, BotW 1.9.0, NCE, 1× handheld
and the 6g AFBC driver with 16 tiler heaps. The game outputs 1280×720
and can use [smaller internal buffers](#where-kakariko-loses-frames-2026-12-12).
The emulator scale and 30 fps cap stayed fixed. The settings differed
only in the cube option. Each pair ran direct first. The starting case
temperatures were 38.1, 38.5, 38.4 and 38.4 °C. Across scored walks the
peak sampled CPU temperature was 86.5 °C with direct rendering and
87.8 °C on the control. The thermal guard stayed enabled.

The village and HUD remained visible on the [direct run](shots/botw-np77-shops-direct-b-r2-end.png)
and the [control](shots/botw-np77-shops-control-b-r2-end.png). The camera turned a
little farther in some walks. The [first control](shots/botw-np77-shops-control-a-r2-end.png)
also ended with a view farther to the right. NPCs, shader compilation
and sunlight varied. Two launches per setting give a useful comparison
for this road, with limited precision for small changes. The captures
cannot rule out visual differences elsewhere. No game crash, guest
memory fault or device loss appeared in the scored runs. The original
save matched the private backup after each test.

### Separate check after the walks

After the second walk in each B launch I recorded five seconds with
Link standing on the road. Both scoring windows had already ended.
The [control](results/trace/botw-np77-shops-control-b/passes.txt) had
281.9 render passes per frame, 78.15 ending at the helper’s shader-read barrier.
The [direct run](results/trace/botw-np77-shops-direct-b/passes.txt)
had 219.6 and 20.09, respectively. The earlier
[diagnostic build](#kakariko-cube-faces-2026-12-12) counted the individual
copies. The release matches only the 8×8 mip of a 16×16, five-level,
six-layer image. Other sizes and incomplete bindings use the original path.

## Kakariko Village with improved buffer tracking (2026-12-12)

**26.85 fps in Kakariko, up from 25.61.** Both launches on Eden RP4
np78 were faster than either [np77 launch with the saved profile](#kakariko-main-road-with-direct-rendering-2026-12-12).
The share of frames displayed for two refreshes rose from 66.0% to
75.8%. The average frame took 37.25 ms. It needs to be 3.92 ms faster
to sustain 30 fps. GPU load still averaged 91%.

| Road facing the shops | 20 s walks in fps | Pooled fps | Two refreshes | p99 ms | Max ms | Over 100 ms | GPU load |
|---|---|---|---|---|---|---|---|
| np77 with direct rendering | 25.49 / 25.29 / 25.97 / 25.72 | **25.61** | 66.0% | 66.64 | 83.31 | 0 | 90.2% |
| [np78 A](shots/botw-np78-shops-ranges-a-r1-pre.png) | 26.89 / 26.76 | **26.83** | 75.7% | 50.08 | 66.65 | 0 | 90.1% |
| [np78 B](shots/botw-np78-shops-ranges-b-r1-pre.png) | 26.94 / 26.79 | **26.86** | 75.9% | 66.63 | 66.66 | 0 | 92.4% |
| np78 combined | 80 s | **26.85** | 75.8% | 50.13 | 66.66 | 0 | 91.2% |

Of 2,151 intervals, 16 lasted one refresh, 1,631 lasted two,
485 lasted three and 19 lasted at least four. The mean absolute
error fell from 6.00 to 4.18 ms. The combined 99th percentile improved,
but the second launch still had enough four-refresh intervals to put
its 99th percentile near 67 ms. The timed runs excluded all diagnostic
captures and included all stalls within each window.

I loaded the [same copied village autosave](#botw-in-kakariko-village-2026-12-12)
for each launch. This is an early-story test state. Link starts near
Impa’s gate, faces the village and walks back and forth across the
[road](harness/bench_botw_kakariko.sh). This tests one busy view.
It does not measure a full route through the village. The HUD, villagers,
tree, shops and fire remained visible in [A](shots/botw-np78-shops-ranges-a-r2-end.png)
and [B](shots/botw-np78-shops-ranges-b-r2-end.png). Sunlight, the camera
angle and NPC positions differed slightly. The np77 runs came first.
The comparison has two launches per build and cannot exclude changes in
cache state or small rendering differences.

BotW 1.9.0 used NCE, 1× handheld output, the same 30 fps limiter and
the [same settings](configs/per-game-rp4/01007EF00011E000.ini) on both
builds. Output is 1280×720. The game also uses 1024×576 and smaller
internal targets. Case readings before launches A and B were 38.3 and
38.4 °C. The CPU sensor reached 92.3 °C once at the end of A with
Android thermal status 4. B reached 89.2 °C in the five-second checks.
Neither run triggered a pause. Both completed without a crash, device
loss or logged guest memory fault. The original save and profile
matched their backups after each launch.

### Why the new build handles uploads differently

Before Vulkan moves a transfer ahead of the current draws, Eden checks
whether they use any of the destination buffer. On np77 a transfer ending
on a 4 KiB boundary could mark the next page, and an overlap check on one
page could include unrelated bytes at its start. Short or unaligned
accesses could also miss the last 64-byte block. The undefined behavior
sanitizer reported a shift by 64 on the old code.

The [new test](eden/test_usage.py) compiles the actual header with the
sanitizer enabled. It checks adjacent pages, partial blocks, end-of-buffer
access, reset, empty spans and invalid ranges, then makes 288,000 randomized
comparisons with a simple block model. The patched header passed. Vulkan
also records external, indirect and unchanged vertex bindings. Unchanged
bindings can survive the frame boundary that clears the tracking bits.
These edits apply to the RP4 Vulkan backend across games. They do not
change the profiles, resolution, game clock or the driver's cache flushes.

### Kakariko upload diagnostics

I recorded a separate walk on each build with the same BotW profile.
The counters cover complete two-second samples inside the walk command
including its start and finish. The trace covers 16 seconds. The display
measurement covers 20 seconds. These windows overlap and have different
endpoints. Neither walk contributes to the headline score.

| Measurement | [np77](results/trace/botw-np77-shops-ranges/uploads.json) | [np78](results/trace/botw-np78-shops-ranges/uploads.json) |
|---|---|---|
| Complete counter samples | 11 in 22.064 s | 11 in 22.055 s |
| Ordered uploads/s | 358.19 | 128.00 |
| Uploads eligible to run early/s | 478.43 | 774.29 |
| Transfers interrupting a render pass/s | 199.33 | 56.09 |
| Of those, compute storage/s | 142.40 | 21.27 |
| Of those, vertex input/s | 56.88 | 34.73 |
| Render passes per guest frame | [223.6](results/trace/botw-np77-shops-ranges/passes.txt) | [222.4](results/trace/botw-np78-shops-ranges/passes.txt) |
| Passes ending at a buffer copy | 7.51 | 1.98 |
| Passes ending at compute dispatch | 12.48 | 16.76 |
| Average time between Vulkan presentation calls | [38.17 ms](results/trace/botw-np77-shops-ranges/presentation.txt) | [36.16 ms](results/trace/botw-np78-shops-ranges/presentation.txt) |
| Displayed fps with tracing | 26.09 | 27.71 |

Interruptions fell 72%, but most of the affected passes still had to
end for the next compute dispatch. Total passes fell only 0.5%.
This comparison includes both the block masks and the added usage marks.
Lighting and the precise camera angle also varied across launches.

To check the counter totals, use `debug.eden.uplog=1` and capture
the upload lines from Android logcat with epoch timestamps. Save the
device-clock start and end times of the walk in seconds, one per line.
Run `python3 -I tools/edentrace/upload_window.py <upload-log> <epochs>`.
The reader checks that the sums by binding match the reported total.
It drops partial samples at the edges.

All [419 old](results/trace/botw-np77-shops-ranges/display.json)
and [442 new](results/trace/botw-np78-shops-ranges/display.json)
presentation calls matched displayed frames. In both eight-second halves
of the new recording the game queued 27.63 frames per second. Changing
when those frames are shown cannot, on its own, supply 30 new frames
per second.

## Mario Kart Stadium with improved buffer tracking (2026-12-12)

The new code also runs in Mario Kart. Two 50cc Grand Prix starts used
the [saved profile](configs/per-game-rp4/0100152000022000.ini) with
12 karts. I checked the Grand Prix prompt, coin and lap counters,
the three priority settings and two 30-second driving windows per launch.
The per-game idle wait stayed off. Each race used a disposable copy.
The original save directories and profile matched after the race.

| Race | 30 s windows in fps | Combined fps | One refresh | p99 ms | Longest ms | Over 100 ms | GPU load |
|---|---|---|---|---|---|---|---|
| [Earlier priority races](#mario-kart-game-thread-priority-2026-12-12) | 57.79 / 56.25 / 55.62 / 57.12 / 57.22 / 56.79 | **56.80** | 95.3% | 33.33 | 416.53 | 5 | 54.6% |
| [np66 standard](#mario-kart-fragment-barrier-comparison-2026-12-12) | 55.32 / 55.29 | **55.30** | 92.6% | 33.33 | 299.92 | 2 | 58.2% |
| [np78 A](shots/mkgp-np78-ranges-a-r1.png) | 54.09 / 54.89 | **54.49** | 92.2% | 33.33 | 349.90 | 5 | 55.2% |
| [np78 B](shots/mkgp-np78-ranges-b-r1.png) | 57.45 / 55.85 | **56.65** | 95.5% | 33.33 | 616.47 | 2 | 58.1% |
| np78 combined | 54.09 / 54.89 / 57.45 / 55.85 | **55.57** | 93.9% | 33.33 | 616.47 | 7 | 56.6% |

The first race averaged 54.49 fps. The second reached 56.65 fps and
included a 616 ms pause. The pair averaged 55.57 fps with seven
pauses over 100 ms. That is below the earlier 56.80 fps and close
to the more recent 55.30. These are historical comparisons. The field
was farther ahead at the beginning of [race A](shots/mkgp-np78-ranges-a-driving.png)
than [race B](shots/mkgp-np78-ranges-b-driving.png). The results do
not establish that the buffer fix made Mario Kart slower or faster.

In the [first race](shots/mkgp-np78-ranges-a-end.png) and the
[second race](shots/mkgp-np78-ranges-b-end.png) the kart and road
retained shading. The CPU readings during driving peaked at 88 °C.
The case sensor reached 50.2 °C in the second launch. The thermal
guard remained active and did not interrupt either race.

The two launches logged 61,302 and 61,344 requests to convert
render-target format zero. A slot with that value is unbound or masked
out. The PanVK code that chooses integer outputs for reflections tried
to convert all eight slots while preparing shaders. The decoder
reported an unimplemented format and used a normalized color format,
which selected a float output. This points to unnecessary work at
startup. It does not establish the cause of the pauses while driving.

## Empty graphics slots in Kakariko and Mario Kart (2026-12-12)

I kept the [buffer range fix](#kakariko-village-with-improved-buffer-tracking-2026-12-12)
and made two changes to Eden RP4 in np79. The shader builder now treats
a missing target as a float output without requesting a nonexistent
pixel format. The [reflection fix](eden/README.md) still selects integer
types for signed and unsigned attachments. During draws, the vertex
buffer loop skips a slot only if it has no buffer, has zero size and
needs no binding update. These changes apply across the Vulkan backend.
The [host tests](eden/test_empty_slots.py) compile both loops. They check
mixed output types, persistent bindings and removal of an old binding.

### Kakariko road

| Build | 20 s windows in fps | Pooled fps | Two refreshes | p99 ms | Longest ms | Over 100 ms | GPU load |
|---|---|---|---|---|---|---|---|
| [np78 A](shots/botw-np78-shops-ranges-a-r1-pre.png) | 26.89 / 26.76 | **26.83** | 75.7% | 50.08 | 66.65 | 0 | 90.1% |
| [np78 B](shots/botw-np78-shops-ranges-b-r1-pre.png) | 26.94 / 26.79 | **26.86** | 75.9% | 66.63 | 66.66 | 0 | 92.4% |
| np78 combined | 26.89 / 26.76 / 26.94 / 26.79 | **26.85** | 75.8% | 50.13 | 66.66 | 0 | 91.2% |
| [np79 A](shots/botw-np79-shops-slots-a-r1-pre.png) | 27.09 / 27.56 | **27.32** | 79.5% | 66.64 | 99.97 | 0 | 92.9% |
| [np79 B](shots/botw-np79-shops-slots-b-r1-pre.png) | 27.49 / 27.36 | **27.43** | 80.2% | 66.64 | 83.32 | 0 | 93.4% |
| np79 combined | 27.09 / 27.56 / 27.49 / 27.36 | **27.38** | 79.9% | 66.64 | 99.97 | 0 | 93.2% |

**The four new walks averaged 27.38 fps.** The average frame in this
view took 36.53 ms, about 3.20 ms over the 30 fps budget. Frames on time rose from 75.8% to 79.9% and the mean
absolute error fell from 4.18 to 3.68 ms. However, the 99th percentile
went from 50.13 to 66.64 ms. Frames lasting at least four refreshes
took up 2.72 seconds of the 80 seconds measured, compared with 1.27
seconds on np78.

| Duration in display refreshes | [np77](#kakariko-main-road-with-direct-rendering-2026-12-12) | np78 | np79 |
|---|---|---|---|
| 1 | 17 | 16 | 31 |
| 2, on time | 1,354 | 1,631 | 1,752 |
| 3 | 643 | 485 | 370 |
| 4 or more | 37 | 19 | 40 |

I counted intervals in each capture by rounding the duration in ms
divided by 16.661. Of the 40 long intervals, 38 lasted four refreshes,
one lasted five and one lasted six. Ten were immediately followed by a
one-refresh interval within the same walk. None exceeded 100 ms.
The [first view](shots/botw-np79-shops-slots-a-r1-pre.png) turned a
little farther right. The [second](shots/botw-np79-shops-slots-b-r2-end.png)
was closer to the earlier views. NPCs, fire, flags, shadows, terrain and
the HUD were visible in both. Light and positions varied. The
[route](harness/bench_botw_kakariko.sh) uses short lateral walks with a
copied early-story autosave. The result covers that view of the
village. During the second launch, one CPU sample reached thermal
status 4 and returned to 0 at the next check.

### Mario Kart Stadium

| Build | 30 s windows in fps | Pooled fps | One refresh | p99 ms | Longest ms | Over 100 ms | GPU load |
|---|---|---|---|---|---|---|---|
| [np78 A](shots/mkgp-np78-ranges-a-r1.png) | 54.09 / 54.89 | **54.49** | 92.2% | 33.33 | 349.90 | 5 | 55.2% |
| [np78 B](shots/mkgp-np78-ranges-b-r1.png) | 57.45 / 55.85 | **56.65** | 95.5% | 33.33 | 616.47 | 2 | 58.1% |
| np78 combined | 54.09 / 54.89 / 57.45 / 55.85 | **55.57** | 93.9% | 33.33 | 616.47 | 7 | 56.6% |
| [np79 A](shots/mkgp-np79-slots-a-r1.png) | 56.45 / 55.92 | **56.19** | 93.7% | 33.33 | 99.97 | 0 | 55.2% |
| [np79 B](shots/mkgp-np79-slots-b-r1.png) | 57.82 / 56.75 | **57.29** | 95.5% | 33.33 | 116.62 | 1 | 57.6% |
| np79 combined | 56.45 / 55.92 / 57.82 / 56.75 | **56.74** | 94.6% | 33.33 | 116.62 | 1 | 56.4% |

**56.74 fps in Grand Prix.** The two np79 races had one pause over
100 ms, down from seven on np78. The longest pause was 116.62 ms.
Race traffic and individual stalls vary. The result is close to the
[earlier 56.80 fps](#mario-kart-game-thread-priority-2026-12-12).
The evidence does not show a sustained speedup against those races.

I checked three images per np79 race. The [kart](shots/mkgp-np79-slots-a-driving.png)
and [road](shots/mkgp-np79-slots-b-end.png) retained shading.
In each 800-pixel-wide screenshot I sampled columns 340–459 and
rows 280–380 inclusive, a rectangle around the driver and rear wheels.
Across these six rectangles, none of the 72,720 pixels had all three
channels at 255. Two pixels in [race B](shots/mkgp-np79-slots-b-r1.png)
had all three channels at least 250. These are resized screenshots
from different points on the course. The sample can catch a large
white patch around the kart but cannot validate every highlight.

### Startup messages and temperature samples

| Launch | Format zero errors | Graphics pipeline log entries before 40 s | First to last entry in s | Peak CPU during timed windows in °C |
|---|---|---|---|---|
| botw-np78-shops-ranges-a | 31,461 | 5,898 | 2.317 | 91.3 |
| botw-np78-shops-ranges-b | 31,477 | 5,904 | 2.260 | 89.5 |
| botw-np79-shops-slots-a | 0 | 5,908 | 2.047 | 91.5 |
| botw-np79-shops-slots-b | 0 | 5,916 | 2.111 | 90.0 |
| mkgp-np78-ranges-a | 61,302 | 9,019 | 4.123 | 87.1 |
| mkgp-np78-ranges-b | 61,344 | 9,019 | 3.867 | 88.4 |
| mkgp-np79-slots-a | 0 | 9,025 | 3.517 | 84.0 |
| mkgp-np79-slots-b | 0 | 9,025 | 3.468 | 85.5 |

The error count covers the saved Eden log from each launch. The time
column is the span of the initial graphics pipeline messages in the
first 40 seconds of that log. It excludes later work during play.
It does not measure time to gameplay. Shader caches can change between
runs. Both edits went into the same build, so their individual effects
on frame time are unknown. No log filter changed.

Each launch used the same settings as the [previous tests](#kakariko-village-with-improved-buffer-tracking-2026-12-12).
The device cooled between launches. The guard remained active. I
restored and verified the original save folders and profiles each time.
Both games used 1× handheld output. BotW 1.9.0 ran on NCE, with
smaller internal render targets visible in earlier traces. Mario Kart
1.0.0 ran a 12-kart 50cc Grand Prix with the saved thread priorities
and no added idle polling. Its loader reports that NCE is unavailable.
Both sets of np78 results precede np79. These are short samples and
do not rule out regressions elsewhere.

## Kakariko frame waits (2026-12-12)

### Why some frames took four refreshes

The [previous four walks](#empty-graphics-slots-in-kakariko-and-mario-kart-2026-12-12)
had 40 frames lasting at least four display refreshes. I recorded an
Eden trace alongside Android’s display timestamps on the same route.
In the [np79 trace](results/trace/botw-np79-shops-timing/copy.json),
four of seven such frames spent 17–45 ms acquiring an image.
That stage includes both Vulkan image acquisition and Eden’s wait for
a previously recorded GPU submission.

Eden recorded the GPU scheduler’s current submission number as it
acquired each image. By that time the GPU thread had already advanced
to work on later submissions. The next use of the same image could
then wait for unrelated work. The [np80 experiment](eden/experiments/np80.patch)
compared that number with the submission that signals this frame’s
render semaphore. Every complete copy in both traces had a later
number at acquisition. The median difference was six submissions
with the change on and nine with it off. Each frame can span
several GPU submissions.

| Trace | Complete copies | Mean acquisition ms | Longest acquisition ms | Acquisitions over 5 ms | Four or more refreshes | Of those, acquisition over 5 ms |
|---|---|---|---|---|---|---|
| [np79](results/trace/botw-np79-shops-timing/copy.json) | 524 | 0.470 | 45.447 | 9 | 7 | 4 |
| [np80 frame submission](results/trace/botw-np80-shops-ready/copy.json) | 520 | 0.096 | 0.152 | 0 | 1 | 0 |
| [np80 original behavior](results/trace/botw-np80-shops-sampled/copy.json) | 521 | 0.197 | 22.157 | 5 | 4 | 3 |

The [trace reader](tools/edentrace/copy_timing.py) matches consecutive
present calls to the display timestamps. The first four numeric columns
use all complete copies. The last two use consecutive matched intervals.
The np80 build recorded the earlier submission number in 520 of 520 copies
when enabled and zero of 521 when disabled. A short trace per setting
helps locate the wait. Only the walks below count toward the score.

### Main road past the shops

The np81 build carries the render submission number with the frame.
Only the BotW profile enables the path that waits for the copy and checks
its fence before presentation. After that check succeeds, Eden uses
the frame’s own submission number if it is earlier and nonzero.
The image acquisition, semaphore waits and copy fence remain in place.
The [host test](eden/test_present_tick.py) exercises the release code
with 48 combinations of flags, wait results and submission numbers.

I used the [same route](#botw-facing-down-the-kakariko-road-2026-12-12)
with a copy of the early story save. Each launch includes two 20 s
walks with no tracing or temporary graphics settings. I pooled the
display intervals for each build. A 30 fps frame should last two
refreshes on this display.

| Build | Walks in fps | Pooled fps | Two refreshes | p99 ms | Longest ms | Over 100 ms | GPU load |
|---|---|---|---|---|---|---|---|
| np79 combined | 27.09 / 27.56 / 27.49 / 27.36 | **27.38** | 79.9% | 66.64 | 99.97 | 0 | 93.2% |
| [np81 A](shots/botw-np81-shops-frame-a-r1-pre.png) | 27.64 / 27.79 | **27.71** | 80.9% | 50.01 | 66.65 | 0 | 92.8% |
| [np81 C](shots/botw-np81-shops-frame-c-r1-pre.png) | 27.39 / 27.09 | **27.24** | 77.4% | 50.01 | 66.65 | 0 | 91.0% |
| np81 combined | 27.64 / 27.79 / 27.39 / 27.09 | **27.47** | 79.2% | 50.01 | 66.65 | 0 | 91.8% |

| Build | Intervals | One refresh | Two | Three | Four or more | Mean absolute error in ms |
|---|---|---|---|---|---|---|
| np79 | 2193 | 31 | 1752 | 370 | 40 | 3.682 |
| np81 | 2199 | 31 | 1741 | 417 | 10 | 3.551 |

The number of frames lasting at least four refreshes fell from
40 to 10 over 80 seconds. The average changed from 27.38 to
**27.47 fps**. The common remaining miss lasts three refreshes,
about 50 ms. This still falls short of a steady 30 fps.

The share on cadence slipped from 79.9% to 79.2% as the count of three-refresh intervals
rose from 370 to 417. The p99 interval fell from 66.64 to 50.01 ms.
I kept the change for the reduction in the longest stalls and the
lower mean absolute timing error. The 0.09 fps difference is smaller
than the variation between launches.

Both scored np79 launches preceded the np81 trials. Short samples,
weather and small changes in camera position limit the comparison.

The GPU averaged 836 MHz during the four np81 walks. The highest
CPU sample in those windows was 89.1 °C. The temperature guard stayed
active. BotW 1.9.0 still uses NCE and 1× handheld
output. The game uses [smaller internal render targets](#where-kakariko-loses-frames-2026-12-12)
alongside the 1280×720 output.

I excluded launch B from scoring. Its first walk measured 27.44 fps. During
the second, [Cado stopped Link](shots/botw-np81-shops-frame-b-r2-end.png)
and the average reached 29.01 fps. The dialogue was still visible
after sleep. I repeated the whole launch on a fresh copy.
The [route script](harness/bench_botw_kakariko.sh) can now check all
four screenshots for the three hearts and minimap. Set
`BOTW_HUD_PYTHON` to a Python interpreter with Pillow installed or
run `python3 -I harness/botw_kakariko_hud.py` followed by the image
paths. The [check](harness/botw_kakariko_hud.py) uses the HUD
on this save at the screenshot size of 800×449. It cannot catch a
prompt that opens and closes between screenshots.

### Waking the Retroid

After the second walk of launch C, I sent the app to the background and put the device to
sleep for 58 seconds. The same process was present at the
[pause screen](shots/botw-np81-shops-frame-c-sleep-paused.png) and after the
[return to gameplay](shots/botw-np81-shops-frame-c-sleep-after-8.png).
The [additional 20 s walk](shots/botw-np81-shops-frame-c-resume-end.png) averaged
**28.51 fps** with 82.5% of frames on time. Its longest interval
was 83.31 ms. I excluded that walk from the score.

### Applet capture resources on np81

The [np80 trace](results/trace/botw-np80-shops-ready/summary.txt)
also showed about 55 ms per second of waiting in the applet capture
layer. The emulator keeps a copy of each frame for system applets.
I tested four rotating sets of capture resources, then the usual
three, using `debug.eden.capture_images`. Both launches kept the copy
on every frame. A 19 s trace overlapped the first 20 s walk of each
launch. A second 20 s walk ran with tracing off. Neither launch
contributes to the main score.

| Slots | Captures | Total slot wait ms | Max wait ms | Matched stalls | Median time to submission ms | Traced fps | Following walk fps | On time | Request to display ms |
|---|---|---|---|---|---|---|---|---|---|
| [4](results/trace/botw-np81-shops-capture4/capture_slots.json) | 523 | 1073.8 | 81.82 | 35 | 49.77 | 27.39 | [27.24](shots/botw-np81-shops-capture4-walk-end.png) | 78.5% | 24.55 |
| [3](results/trace/botw-np81-shops-capture3/capture_slots.json) | 524 | 1135.8 | 70.95 | 47 | 32.13 | 27.56 | [27.21](shots/botw-np81-shops-capture3-walk-end.png) | 77.1% | 24.43 |

The [reader](tools/edentrace/capture_slots.py) checks the order of
the resource slots. When the capture layer waits on a semaphore,
its submission number identifies the work from the previous use of
that slot. For those cases only, I measured from the end of the prior
slot wait to the start of that submission on the Vulkan worker.
The last three columns cover the second walk. The last column gives the [median time](tools/edentrace/refresh.py)
from Android’s presentation request to display.
Neither measure includes the full path from the controller to the
screen.

Four slots reduced the total slot wait by 62 ms over 19 s. The
longest wait rose by 11 ms. The next walks were within 0.03 fps
of each other. With just one launch per setting there is no clear
case for adding a slot. I kept the usual three and verified that
the temporary properties were clear.

The [road](shots/botw-np81-shops-frame-a-r2-end.png), [villagers](shots/botw-np81-shops-frame-c-r1-pre.png),
shops, smoke, shadows and HUD were visible at the checkpoints. I saw
no missing terrain or persistent corruption after wake. The logs for
these launches contained no guest faults, unmapped accesses or Vulkan
device loss. These short walks do not cover the full village or later
story events. I restored the original save and game profile after
each launch and verified the file hashes. The installed Eden RP4 np81
package and the [release patch](eden/rp4-tuning.diff) matched the tested
build. Other games were not benchmarked in this experiment.

## Kakariko GPU timing and submission boundaries (2026-12-12)

### Measuring the same view

Eden can time a render pass by adding GPU timestamps at its start
and end. The instrumentation itself slows the game down. With the
profiler active from launch on np81, the usual right-stick turns
ended at a [side path](shots/botw-np81-shops-profile-trace-pre.png).
That [trace](results/trace/botw-np81-shops-profile/sizes.txt)
measured 15.83 fps on the display and averaged 7.4 timed passes per
frame for the five-attachment scene target. I excluded it from the
comparison.

The [np82 patch](eden/experiments/np82.patch) starts collecting GPU
timestamps only during the trace when `debug.eden.gpuprof=1`. The same
turns then landed on the [main road](shots/botw-np82-shops-gpuroad-trace-pre.png).
The [profile at the shops](results/trace/botw-np82-shops-gpuroad/sizes.txt)
ran at 14.96 fps with timestamps active.
Each row groups passes by size and attachment count. Times include
synchronization and vary with the profiling overhead. They show where
to investigate. They cannot predict how many milliseconds a change
will save in normal gameplay.

| Target | Passes per guest frame | Summed GPU time per frame in ms |
|---|---|---|
| 1024×576 with five attachments | 11.5 | 12.43 |
| 720×720 with one attachment | 6.0 | 7.21 |
| 512×288 with two attachments | 18.2 | 4.04 |
| 1024×576 with two attachments | 9.1 | 3.59 |
| 1024×576 with six attachments | 3.1 | 3.08 |

The [draw counter trace](results/trace/botw-np82-shops-gpuroad/batches.json)
covered 283 complete guest intervals. Android checks for a submission
at counts 3, 7, 11 and so on, so the usual limit of 512 fired at
515. In 2,120 of the 2,121 cases when the counter ended an active
pass, the next pass had the same framebuffer identifier and area.
That included 940 matches for the five-attachment target and 849
for the 720×720 target. The trace keeps only the low 32 bits of the
identifier. A matching pair cannot prove every attachment was identical.

Compute dispatches also interrupted rendering. Every compute pipeline
configured during the five-attachment pass had at least seven writable
storage buffer descriptors and four image or texture descriptors.
I preserved their ordering. Moving this work would require knowing
whether earlier draws read or wrote the same data.

### Submitting at existing breaks

Setting `debug.eden.boundary=128` lets the renderer submit a batch
before the next draw or dispatch when the counter is at least 128
and no render pass is active. The usual count limit still applies
within a long pass. Zero disables early submission. I tested the
usual limit and a limit of 640 using `debug.eden.flush_draws`.
The [older test](#botw-190-runs-natively-nce-submit-interval-np46-doesnt-help-2026-12-12)
showed a slowdown with much larger limits.

I ran two 20 s walks per launch on the same test save at 1× handheld
output with NCE. The first walk included 19 s of lightweight event
tracing without GPU timestamps. The second ran with tracing off.
The rows below follow test order. None of these experiments contributes
to the [release score](#kakariko-frame-waits-2026-12-12).

The first table gives counts per guest interval during tracing.
The two target columns break down the matching reopens.

| Threshold / limit | Reopens at the limit | 1024×576 with five attachments | 720×720 | Early submissions | Total passes |
|---|---|---|---|---|---|
| [128 / 512](results/trace/botw-np82-shops-early128/batches.json) | 5.10 | 3.00 | 2.00 | 7.77 | 221.05 |
| [0 / 512](results/trace/botw-np82-shops-regular/batches.json) | 7.51 | 3.34 | 3.00 | 0.00 | 219.03 |
| [128 / 640](results/trace/botw-np82-shops-early640/batches.json) | 3.00 | 2.00 | 1.00 | 7.80 | 216.24 |

In the second table, all columns after traced fps refer to the
second walk. I used Android display timestamps for both rates.

| Threshold / limit | Traced fps | Second walk fps | On time | p99 ms | Longest ms | Four or more refreshes | GPU load | Peak CPU °C |
|---|---|---|---|---|---|---|---|---|
| [128 / 512](shots/botw-np82-shops-early128-walk-end.png) | 27.49 | 27.06 | 76.8% | 50.00 | 50.20 | 0 | 92.7% | 88.4 |
| [0 / 512](shots/botw-np82-shops-regular-walk-end.png) | 27.54 | 27.21 | 76.9% | 49.99 | 83.30 | 2 | 91.4% | 90.8 |
| [128 / 640](shots/botw-np82-shops-early640-walk-end.png) | 27.31 | 26.91 | 74.6% | 50.01 | 66.64 | 1 | 92.2% | 89.1 |

The 640 limit with early submission eliminated about 60% of the
matching reopens at the draw limit. It saved fewer passes overall.
For example, in the [usual run](results/trace/botw-np82-shops-regular/passes.txt),
14.17 passes per frame ended at a compute dispatch, compared with
16.03 in the [640 trial](results/trace/botw-np82-shops-early640/passes.txt).
The total also varies with the scene. Neither early submission trial
improved average fps on the second walk. I removed both changes.

To reproduce the counters, apply np82 to np81, record an Eden trace
and run `python3 -I tools/edentrace/batches.py TRACE THRESHOLD`. Use
the actual value of `debug.eden.boundary`. The reader checks that each
eligible boundary triggers a submission. It only counts a reopen if
the next pass on the recording thread has the same handle fragment,
size and attachment count. The [GPU time reader](tools/edentrace/gpupasses.py)
uses the folder containing the binary trace.

### Combining commands for the Vulkan worker

Eden normally hands the worker a chunk of commands every four draws
or dispatches. The [np83 experiment](eden/experiments/np83.patch)
keeps adding commands to the current chunk if the worker already has
another one queued. With `debug.eden.combine=16`, the producer still
hands off the chunk at the regular 16-count boundaries, when the
queue empties, when the chunk fills or when a submission or an explicit
flush requires it. Zero restores the regular schedule.

The [counter reader](tools/edentrace/worker_chunks.py) groups events
104–107 by GPU submission and excludes the partial guest intervals at
both ends. Counts below are per guest interval, except for the last two
columns. Those show the 95th percentile and maximum of the largest queue
depth observed before a handoff in each group. Combining work makes each
chunk larger, so these counts cannot measure latency or worker wakeups.

| Setting | Intervals | GPU submissions | Chunks sent | Handoffs skipped | Queue p95 | Queue max |
|---|---|---|---|---|---|---|
| [16](results/trace/botw-np83-shops-combine16/worker.json) | 513 | 19.18 | 471.62 | 755.63 | 336 | 676 |
| [0](results/trace/botw-np83-shops-uncombined/worker.json) | 518 | 19.03 | 1244.76 | 0 | 2412 | 3599 |

| Setting | Traced fps | Second walk fps | On time | p99 ms | Longest ms | Four or more refreshes | GPU load | Peak CPU °C |
|---|---|---|---|---|---|---|---|---|
| [16](shots/botw-np83-shops-combine16-walk-end.png) | 27.09 | 26.94 | 76.1% | 50.00 | 50.02 | 0 | 91.2% | 89.5 |
| [0](shots/botw-np83-shops-uncombined-walk-end.png) | 27.19 | 27.26 | 78.8% | 50.01 | 66.64 | 2 | 91.4% | 90.3 |

Sending 62% fewer chunks did little for the display. The second walk
had fewer long stalls but also fewer frames on time. During the traced
walk, six frames took at least four refreshes with combining enabled
and one did with it off. I removed the change. I ran one launch per
setting for both experiments. The camera, lighting and villagers varied
slightly. The screenshots show the same road, shops and campfire with
the gameplay HUD visible. These short comparisons show no reliable
gain and cannot establish the size of a slowdown.

### Kakariko render resolution

The Retroid ran BotW 1.9.0 with NCE at 1× handheld throughout. The
[scene size reader](tools/edentrace/scene_sizes.py) counts each combination
of render area and attachment count once between successive starts of
`RendererVulkan::Composite`. It excludes traces with GPU timestamps.
These boundaries differ slightly from the guest buffer queue events
used above. All six samples come from the main road.

| Sample | Complete intervals | 1024×576 with five attachments | 1024×576 with six attachments | 1280×720 with one attachment |
|---|---|---|---|---|
| [np81 release](results/trace/botw-np81-shops-capture3/scene.json) | 524 | 524 | 524 | 524 |
| [np82 early](results/trace/botw-np82-shops-early128/scene.json) | 521 | 521 | 521 | 521 |
| [np82 regular](results/trace/botw-np82-shops-regular/scene.json) | 521 | 521 | 521 | 521 |
| [np82 early with 640](results/trace/botw-np82-shops-early640/scene.json) | 519 | 519 | 519 | 519 |
| [np83 combined](results/trace/botw-np83-shops-combine16/scene.json) | 513 | 513 | 513 | 513 |
| [np83 regular](results/trace/botw-np83-shops-uncombined/scene.json) | 519 | 519 | 519 | 519 |

All 3,117 intervals included the smaller scene targets alongside
1280×720 passes. None included a 1280×720 pass with five or six
attachments. The 1024×576 areas have 64% of the pixels of 1280×720.
The render areas alone cannot identify the contents of every attachment
or the resolution of individual effects. The output is 720p, but these
samples show the game uses smaller internal targets throughout the walk.
Kakariko still falls short of steady 30 fps and a full 720p scene.

As a check, the same reader found [three sizes in an earlier forest
trace](results/trace/botw-np55-forest-draw/scene.json). Among 286
intervals the six-attachment area appeared at 1024×576 in 282, at
1088×612 in two and at 1152×648 in two. That different scene and
build only serve to check that the reader detects changes of size.

### Restoring the tested release

I rebuilt the np81 source as np84 so Android could update the
side-by-side app in place. The installed APK matched the signed build.
The native library in np84 matched np81 byte for byte, as did the
source patch. The [27.47 fps result](#kakariko-frame-waits-2026-12-12)
comes from the four np81 walks. I did not rescore the release from
the experimental walks. Original saves and profiles for BotW, Mario
Kart, Link’s Awakening, Paper Mario and LEGO Horizon matched their
backups or tracked settings. The test properties were clear, both
emulators were closed and the Retroid was asleep with thermal status 0.

## Kakariko depth passes and image downloads (2026-12-12)

### Three square depth targets

The [timed run at the shops](#kakariko-gpu-timing-and-submission-boundaries-2026-12-12)
showed six 720×720 render passes per frame. The [np85 probe](eden/experiments/np85.patch)
recorded the image aspect at the start of each large square pass with one
attachment. The 720×720 images used only depth. The 512×512 and 1024×1024
images used color. Three full depth clears occurred per frame.

On Android, Eden periodically submits commands after about 512 draws
or dispatches. A submission closes the open pass. With
`debug.eden.depth_cap=1280`, I let the large square depth passes run past
the normal limit, up to the next counter check at 1,283. I also submitted
at the next draw or dispatch after a depth pass ended if at least 128
commands had accumulated and no new pass was active. Explicit flushes
and synchronization stayed in place. Zero selects the regular schedule.

I used the same copy of the Kakariko save, camera turns, 1× handheld
setting, NCE and PanVK driver as in the release tests. Each launch had
two 20 s walks. The first included a 19 s Eden trace without GPU
timestamps. The second ran without tracing. A guard interrupted one
control during the second walk. I excluded that launch and repeated it.

The [reader](tools/edentrace/depth_passes.py) counts complete intervals
between starts of Vulkan composition. Counts after the interval column
are per interval. Reopens require the same render area, attachment count
and low 32 bits of the framebuffer handle immediately after a cut.

| Setting | Intervals | Depth passes | Cuts | Reopens | Submits after depth | All passes |
|---|---|---|---|---|---|---|
| [1280](results/trace/botw-np85-shops-depth1280/depth.json) | 518 | 3.15 | 0.00 | 0.00 | 3.00 | 216.37 |
| [0](results/trace/botw-np85-shops-control/depth.json) | 526 | 6.16 | 3.00 | 3.00 | 0.00 | 221.36 |

The 1,280 setting avoided the periodic cuts. The largest counter at
a submission after a depth pass was 1,246. Other commands, including
buffer transfers, can still split a pass. Both traces had 1024×576
targets with five and six attachments alongside 1280×720 passes in
every interval.

Both fps columns below use Android presentation times. The remaining
columns cover the second walk. On time means two display refreshes.

| Setting | Traced fps | Second walk fps | On time | p99 ms | Longest ms | Four or more refreshes | GPU load | Peak CPU °C |
|---|---|---|---|---|---|---|---|---|
| [1280](shots/botw-np85-shops-depth1280-walk-end.png) | 27.41 | 27.41 | 79.2% | 50.00 | 66.65 | 2 | 94.2% | 87.2 |
| [0](shots/botw-np85-shops-control-walk-end.png) | 27.76 | 27.46 | 79.3% | 50.00 | 66.67 | 2 | 92.4% | 90.8 |

The difference was 0.05 fps in favor of the control. Each walk had
two frames lasting four refreshes. The views showed the shops, fire
and villagers, with small differences in camera angle and shadows.
One clean launch per setting shows no reason to keep the change.
I removed it. The [four release walks](#kakariko-frame-waits-2026-12-12)
remain the reference.

### What ended the 1920×1080 pass

The [np86 probe](eden/experiments/np86.patch) compares the actual source
image handle of a download with the active attachments just before
Eden ends a render pass. In 526 complete intervals on the main road
there were [3,715 calls](results/trace/botw-np86-shops-transfers/downloads.json)
to copy an image to a buffer. All had one region and one destination.
Of these, 543 ended an active render pass. **None of the 543 read an
attachment of that pass.**

| Active area | Source region | Buffer range | Calls |
|---|---|---|---|
| 1920×1080 | 8×8 | 1,024 bytes | 509 |
| 1920×1080 | 16×1 | 128 bytes | 17 |
| 512×288 | 8×8 | 1,024 bytes | 17 |

The [1280×720 output and 1024×576 scene passes](results/trace/botw-np86-shops-transfers/scene.json)
were still present. The largest regular download was a 512×512 color
image, once per interval with no open render pass. Its buffer range
was 1 MiB. All downloads together averaged 1.11 MiB of buffer ranges
per interval, including any padding. These ranges do not measure bus
traffic. The [reader](tools/edentrace/downloads.py) counts calls and
reports the first copy region of each.

The [four-second PanVK trace](results/trace/botw-np86-shops-transfers/queues.txt)
fell entirely within the first walk, from 8.50 to 12.50 s of Eden’s trace.
It covered 111 composition starts and 55,693 completed GPU jobs. The
fragment slot spent an estimated 1,834 ms waiting for dependencies and
52 ms waiting for new submissions. The [dependency chains](results/trace/botw-np86-shops-transfers/stacks.txt)
led back to image downloads for [167.9 ms](#matching-recycled-job-chains)
of those gaps after correcting the job lookup. Some of that
time overlaps other work. The reader uses driver completion events,
so the figures include time before a completion was observed.

The [first walk](shots/botw-np86-shops-transfers-trace-end.png) stayed
in gameplay. Guard dialogue appeared by the end of the next walk.
I excluded the second walk and its CPU profile. Both walks were
diagnostics and neither contributes to the score.

### Grouping the image downloads

Eden already allocates one staging buffer when it commits several
pending image downloads together. The original path puts a pair of
Vulkan barriers around each image transfer. I tested using one pair
around the whole group. Every destination copy is still issued in
order. The layout changes cover each source image and the final
memory barrier keeps the original access and stage masks.

The [first attempt](eden/experiments/np87.patch) only accepted distinct
tiled 2D images. The [counters](results/trace/botw-np87-shops-together/groups.json)
showed 947 candidate groups but zero accepted in 517 intervals.
The display reader also flagged an ambiguous presentation match in that
trace. I kept only the group counts.

The [np88 patch](eden/experiments/np88.patch) adds linear sources and
can transition a repeated source once while retaining all its copies.
It checks all images and destination ranges before recording anything.
The group must contain 2–16 single-layer, single-level, single-sampled
color images at their original scale. Mixed DMA and regular downloads,
unexpected staging sizes and unsupported images keep the individual
path. The [recording test](eden/experiments/test_staging_copies.py)
exercises the function from the patch with simulated images and a
mock command buffer. It compares destination bytes and offsets,
checks transitions and verifies that rejected groups leave the
staging cursor and queue untouched. This test does not read back
or compare live game memory.

I ran np88 with grouping on, then off. For the second pair I
reversed the order. The gate guard interrupted the second walk on
two attempts to start that pair. Both launches were excluded.
I shortened the last camera turn from 0.47 to 0.37 seconds on both
sides of the second pair. The earlier turns and walking inputs stayed
the same. Compare within each pair because the angle changes how much
of the road is visible.

The first walk included a trace. Every complete interval had
1280×720 output and both five- and six-attachment 1024×576 passes.
The [reader](tools/edentrace/readback_groups.py) counts the groups
and the individual image copies within them. Each accepted group
saves two barrier calls per image after the first. The counts describe
the submitted commands. GPU time can vary independently.

| Grouping and last turn | Intervals | Candidates | Grouped | Images copied in groups | Barrier calls saved per interval |
|---|---|---|---|---|---|
| [On · 0.47 s](results/trace/botw-np88-shops-shared/groups.json) | 524 | 976 | 976 | 3269 | 8.75 |
| [Off · 0.47 s](results/trace/botw-np88-shops-separate/groups.json) | 521 | 984 | 0 | 0 | 0.00 |
| [Off · 0.37 s](results/trace/botw-np88-shops-separate-wide/groups.json) | 524 | 997 | 0 | 0 | 0.00 |
| [On · 0.37 s](results/trace/botw-np88-shops-shared-wide/groups.json) | 523 | 1008 | 1008 | 3347 | 8.94 |

With grouping enabled, all 1,984 eligible groups used the new path.
The 6,616 copies were from linear images. Across 1,047 intervals
Eden issued 9,264 fewer barrier calls than the individual path
would require. Both controls used individual transfers throughout.

The first fps column covers the traced walk. All other columns
describe the 20 s walk with tracing off.

| Grouping and last turn | Traced fps | Second walk fps | On time | p99 ms | Longest ms | Four or more refreshes | GPU load | Peak CPU °C |
|---|---|---|---|---|---|---|---|---|
| [On · 0.47 s](shots/botw-np88-shops-shared-walk-end.png) | 27.69 | 27.84 | 81.2% | 50.01 | 66.65 | 4 | 92.7% | 89.5 |
| [Off · 0.47 s](shots/botw-np88-shops-separate-walk-end.png) | 27.59 | 27.19 | 77.4% | 50.01 | 66.65 | 4 | 90.8% | 91.0 |
| [Off · 0.37 s](shots/botw-np88-shops-separate-wide-walk-end.png) | 27.49 | 27.39 | 78.8% | 50.01 | 66.64 | 3 | 92.4% | 89.7 |
| [On · 0.37 s](shots/botw-np88-shops-shared-wide-walk-end.png) | 27.51 | 27.19 | 76.1% | 50.00 | 66.64 | 1 | 91.5% | 91.0 |

Grouping gained 0.65 fps in the first pair and lost 0.20 fps in
the second. The pooled second walks averaged 27.51 fps with
grouping and 27.29 fps without it. The share of frames on time
was 78.7% and 78.1% respectively. Five frames lasted at least four
refreshes with grouping and seven without it. Each figure covers
only 40 seconds. The traced walks differed by 0.10 and 0.02 fps.

The separate thermal monitor recorded two isolated CPU status 4
samples in the last launch, peaking at 91.9 °C. The guard did
not pause either walk. The table reports the peak within each
untraced benchmark. Small differences in view and temperature
could account for differences this size. The change in direction
between pairs gives too little evidence to enable grouping.

### Build left on the Retroid

I removed the probes and both experimental changes. Eden RP4 np89
matches the np81 native library byte for byte. The saved profiles,
including the one for BotW, and the original game saves passed
their checks. The private Kakariko copy is separate. Its [early story
state](#how-to-repeat-the-village-walk) can affect which villagers
are present.

The [four np81 walks](#kakariko-frame-waits-2026-12-12) remain the
reference at **27.47 fps** and **79.2%** on time. The game is still
short of steady 30 fps. At 1× handheld output the smaller scene
passes persist. These results do not establish full 720p internal
rendering.

## Kakariko graphics uniforms (2026-12-12)

### CPU and GPU queues on np89

I loaded the [same early Kakariko save](#how-to-repeat-the-village-walk)
on a test copy and used the [road route](harness/bench_botw_kakariko.sh)
with a 0.37 s final turn. The HUD, shops, villagers and fire were visible
in both the [first](shots/botw-np89-shops-samples-trace-end.png) and
[second](shots/botw-np89-shops-samples-walk-end.png) walks. Each walk
lasted 20 s. Both had profiling overhead and neither contributes to
the release score. The emulator ran BotW 1.9.0 with NCE at 1× handheld
output on PanVK 6g-afbc-h16.

On the first walk the [driver](results/trace/botw-np89-shops-samples/queues.txt)
tracked 57,619 GPU jobs in four seconds. It attributed 23 ms on the
fragment job slot to waiting for new submissions and 1,808 ms to
waiting for dependencies. On the vertex and tiling slot the figures
were 34 ms and 1,078 ms respectively. These are estimates from completion
events. Work on different slots overlaps. Reducing CPU time by itself
has limited room to help if the GPU is already busy. Reusing uniform
uploads could also reduce traffic to shared memory.

On the second walk I sampled the CPU threads that prepare graphics
commands and send them to Vulkan. The driver collected 4,826 stack
samples in a 14 s window within the walk, including 352 for the
fence thread. The [symbolized stacks](results/trace/botw-np89-shops-samples/symbols.txt)
give percentages of samples on each thread. A function can appear
in several overlapping counts.

| Thread | Samples | Function | Stacks including that function |
|---|---|---|---|
| GPU | 2,851 | BindHostGraphicsUniformBuffers | 12.9% |
| VulkanWorker | 1,623 | prepare_push_uniforms | 25.3% |

The BotW profile streams uniform buffers. Eden reads guest shader
inputs into a mapped allocation and binds its address. PanVK can
[cache some uniform reads](panvk/README.md) until the next submission,
but a fresh allocation normally gives it a different address even
when two draws use identical bytes.

### Exact comparisons within a submission

The [np90 patch](eden/experiments/np90.patch) tests reusing the Vulkan
binding for a graphics uniform already on the streaming path. It leaves
compute uniforms, the normal buffer cache and the decision to stream
unchanged. The test covers sizes from 1 to 4,096 bytes.

Each request reads the guest bytes once into a spare CPU buffer. The
guest address picks one of 128 entries. To reuse the upload, the entry
must have the same address, the same scheduler tick, at least the
requested size and identical bytes over the entire requested range.
A hit binds the original buffer and offset with the requested size.
A miss gets a fresh allocation and stores the new snapshot. This
avoids reading from the write-combined upload mapping. Collisions evict
only CPU metadata and snapshots. The staging pool still owns the GPU
buffers.

The [host test](eden/experiments/test_uniform_reuse.py) compiles the
cache and binding method from the patch with a simulated guest and
recycling staging pool. It checks exact descriptor bytes in 24,000
randomized sequences plus fixed cases for smaller prefixes, changed
first and last bytes, address collisions, disabled caching, unsupported
sizes and submission changes. It also checks that the spare snapshot
is separate from every occupied entry.

The [np91 patch](eden/experiments/np91.patch) adds a separate 32-entry
table for 4,097–65,536 bytes. The two tables can run independently.
An optional fast path compares a candidate directly with mapped guest
memory if it fits on one 4 KiB page. It takes a fresh snapshot for a
miss. A missing pointer or crossing a page boundary sends the comparison
through Eden’s usual guest read. The host test exercises these cases,
including disabled tables and reusing the same guest address with
different sizes.

### Kakariko measurements

I used the same 0.37 s final camera turn and walked twice per launch.
Android display timings cover 20 s in each walk. The first included
19 s of Eden tracing without GPU timestamps. The second ran with tracing
off. Both used each build’s counters. They add work to the control
too. The screenshots show small differences in angle and the NPCs move.

In pair A I tried the small table before the control. For B I reversed
the order. After the first B attempt with reuse enabled the thermal
guard paused the game at the end of the walk. The last two CPU thermal
samples had status 4, with a peak of 91.1 °C. The case sensor reached
50.1 °C. I excluded the whole launch and retried it as B2. The launch
cooldown threshold for the case changed from 38.5 to 36.8 °C starting
with B2. The guard stayed active throughout. B2 started at 36.6 °C.
The initial case temperatures for A were 36.4 °C with reuse
and 38.5 °C without it. The B control started at 38.5 °C. Both
comparisons favor the cooler launch, so the two pairs alone cannot
separate the effect of reuse from the effect of temperature.

The [counter reader](tools/edentrace/uniform_reuse.py) checks the marker
order, thread, mode and bounds on each size class. It counts only
intervals with a full counter bundle at both ends. All columns after
the interval count are averages per interval. “Fresh” allocates for
each request. “Small” checks only requests up to 4 KiB.
“Both direct” uses both tables and the one-page fast path.
“Small direct” uses the same fast path with the small table only.
“Changed” means the bytes differed despite matching the address,
submission and size requirements. Saved MiB counts the bytes Eden avoided writing
to upload memory. CPU snapshots and comparisons still cost time.

| Experiment | Intervals | Requests | Hits | Changed | Requested MiB | Saved MiB | Of which large |
|---|---|---|---|---|---|---|---|
| [np90 small A](results/trace/botw-np90-shops-reuse-a/uniforms.json) | 518 | 20,961 | 15,970 | 273 | 20.07 | 5.00 | 0.00 |
| [np90 fresh A](results/trace/botw-np90-shops-fresh-a/uniforms.json) | 519 | 20,206 | 0 | 0 | 19.85 | 0.00 | 0.00 |
| [np91 fresh B](results/trace/botw-np91-shops-fresh-b/uniforms.json) | 510 | 21,172 | 0 | 0 | 20.32 | 0.00 | 0.00 |
| [np91 small B2](results/trace/botw-np91-shops-reuse-b2/uniforms.json) | 517 | 20,291 | 15,286 | 276 | 19.97 | 4.85 | 0.00 |
| [np91 both direct A](results/trace/botw-np91-shops-both-a/uniforms.json) | 507 | 20,372 | 15,467 | 497 | 20.06 | 5.10 | 0.17 |
| [np91 small direct A](results/trace/botw-np91-shops-direct-a/uniforms.json) | 525 | 20,217 | 15,123 | 276 | 19.86 | 4.72 | 0.00 |
| [np91 fresh C](results/trace/botw-np91-shops-fresh-c/uniforms.json) | 517 | 20,312 | 0 | 0 | 19.98 | 0.00 | 0.00 |

The traced walk supplied the first three numeric columns. Submit is
time inside submission on the Vulkan worker. Recording wait counts
completed semaphore waits on Eden’s GPU thread. These times overlap
work on other threads. The remaining columns cover the second walk.
On time means exactly two display refreshes.

| Experiment | Traced fps | Submit ms/s | Recording wait ms/s | Untraced fps | On time | p99 ms | Longest ms | Four refreshes or more | GPU load | CPU peak °C |
|---|---|---|---|---|---|---|---|---|---|---|
| [np90 small A](shots/botw-np90-shops-reuse-a-walk-end.png) | 27.46 | 141.4 | 0.0 | 27.69 | 79.6% | 50.00 | 50.16 | 0 | 89.3% | 89.3 |
| [np90 fresh A](shots/botw-np90-shops-fresh-a-walk-end.png) | 27.29 | 405.2 | 56.4 | 26.89 | 75.1% | 50.00 | 66.66 | 3 | 91.2% | 87.9 |
| [np91 fresh B](shots/botw-np91-shops-fresh-b-walk-end.png) | 26.99 | 381.5 | 47.0 | 26.84 | 76.0% | 50.00 | 50.15 | 0 | 92.6% | 89.8 |
| [np91 small B2](shots/botw-np91-shops-reuse-b2-walk-end.png) | 27.41 | 135.9 | 0.0 | 27.14 | 76.8% | 50.00 | 66.64 | 1 | 88.3% | 90.6 |
| [np91 both direct A](shots/botw-np91-shops-both-a-walk-end.png) | 26.86 | 137.6 | 0.0 | 26.44 | 70.7% | 50.00 | 66.65 | 2 | 87.2% | 89.0 |
| [np91 small direct A](shots/botw-np91-shops-direct-a-walk-end.png) | 27.86 | 203.6 | 6.0 | 27.39 | 78.3% | 49.99 | 50.00 | 0 | 90.7% | 88.9 |
| [np91 fresh C](shots/botw-np91-shops-fresh-c-walk-end.png) | 27.36 | 350.1 | 45.6 | 27.36 | 78.8% | 50.00 | 50.13 | 0 | 92.2% | 90.8 |

The small table reused **75.8% of requests** and saved **4.93 MiB**
per interval, 24.6% of the requested bytes. In both traces, time
inside submission fell by more than half and the recording thread
had no completed semaphore waits. Less time waiting can also mean
more time spent preparing commands. The number of waits alone does
not establish a speedup.

The two untraced walks with the small table averaged **27.41 fps**
with **78.2%** on time. The two controls averaged **26.86 fps** with
**75.5%** on time. One frame lasted at least four refreshes with reuse
and three without it. Each setting covered 40 s. The [request-to-display
median in A](results/trace/botw-np90-shops-reuse-a/refresh.json)
was 26.05 ms with reuse and [24.22 ms without](results/trace/botw-np90-shops-fresh-a/refresh.json).
In B it was [23.79 ms with reuse](results/trace/botw-np91-shops-reuse-b2/refresh.json)
and [24.64 ms without](results/trace/botw-np91-shops-fresh-b/refresh.json).
These are the times from the Android presentation request, excluding
earlier input and rendering work.

Even though both comparisons favored the small table, the
[previous release](#kakariko-frame-waits-2026-12-12) averaged
27.47 fps with 79.2% on time. That was a different set of walks
with a 0.47 s turn. The first four tests alone give little reason
to change the game profile.

### Direct comparisons and the cooler control

The next three launches started with case readings of 36.7, 36.7
and 36.8 °C in table order. With both tables enabled, large requests
averaged 14.14 MiB per interval but only 0.17 MiB could be reused.
There were about 221 unequal comparisons and 32 hits among 259 large
requests per interval. Checking those inputs added copying and comparison
work. The [untraced walk](shots/botw-np91-shops-both-a-walk-end.png)
averaged 26.44 fps and 70.7% on time.

With only the small table and the direct comparison, the untraced walk
averaged **27.39 fps**, against **27.36** for the cooler control.
The control had 78.8% of frames on time against 78.3% with reuse.
Neither walk had a frame spanning four refreshes. The
[median request-to-display time with reuse](results/trace/botw-np91-shops-direct-a/refresh.json)
was 23.19 ms and the [control median](results/trace/botw-np91-shops-fresh-c/refresh.json)
was 24.35 ms. There is only one launch per setting at these temperatures.
The high traced result of 27.86 fps did not hold in the second walk.

The [np89 profile](results/trace/botw-np89-shops-samples/scene.json)
and the seven complete [np90](results/trace/botw-np90-shops-reuse-a/scene.json)
and [np91](results/trace/botw-np91-shops-fresh-c/scene.json) traces had
4,136 complete composition intervals. Every one included 1024×576
passes with five and six attachments, plus a 1280×720 pass with one.
None had 1280×720 with five or six attachments. The 1× setting
preserves 720p output. Full internal 720p remains unverified.

I removed the experimental caches. The library packaged in Eden RP4
np92 matches np81 byte for byte. All five tested games’ original
saves and profiles passed their checks. The release score stays
**27.47 fps** on the road.

## Kakariko GPU time by render area (2026-12-12)

### Matching recycled job chains

The driver records a batch’s call stack when it submits the batch,
then records the job chains in queue order. It can reuse a chain
address within a few seconds. The old report looked up every job using
the last call stack for that address. The [new reader](tools/atrace/jobs.py)
aligns the ordered sequences of chain addresses from the two files.
It requires a unique longest overlap and allows unmatched ends.
The [stack report](tools/atrace/stacks.py) now uses the call site
of the matching occurrence.

| Road capture | Chain matches | Different opening site from old lookup | Unmatched queue records | Unmatched batch keys |
|---|---|---|---|---|
| [np74](results/trace/botw-np74-shops-diagnostic/stacks.txt) | 47,384 | 111 | 1 | 2 |
| [np86](results/trace/botw-np86-shops-transfers/stacks.txt) | 53,726 | 214 | 1 | 0 |
| [np89](results/trace/botw-np89-shops-samples/stacks.txt) | 55,598 | 277 | 1 | 2 |

I recomputed those three stack reports. For np86 the estimate of
fragment-slot dependency gaps attributed to image downloads changed
from 162.6 to **167.9 ms** in four seconds. Job completion timestamps
and the display measurements are unaffected.

### Where the vertex and tiling work goes

The [render area reader](tools/atrace/pass_cost.py) finds the two
adjacent composition passes that draw the applet and display layers.
It counts the scheduler’s render passes between successive pairs
and looks for that exact sequence of counts in Eden’s recording.
Each of the three sequences occurred once. Within each interval the
reader assigns the passes in order. Of 294 aligned intervals, 293
had complete timings for both slots on every assigned pass. One np86
interval lacked complete job information and was excluded.

For each job slot, the time estimate runs from the latest of submission,
the observed completions of dependencies and the previous completion on
the same slot to the observed completion of this job. PanVK can observe
several completions together. That can shift time between nearby
passes. The figures estimate occupancy and include observation delays.
The slots overlap. Adding their times would double-count work. These
recordings used the driver tracer without per-pass GPU timestamps.

The table gives mean milliseconds per measured interval on the vertex
and tiling slot. The last column gives the combined share of the first
two targets among the matched scheduler passes on that slot. The
denominator excludes present, transfer and other jobs outside these
passes.

| Capture | Intervals | 1024×576, five attachments | 720×720, one | 512×288, two | 64×64, two | First two combined |
|---|---|---|---|---|---|---|
| [np74](results/trace/botw-np74-shops-diagnostic/pass_cost.json) | 75 | 9.35 | 5.44 | 1.91 | 0.93 | 56.5% |
| [np86](results/trace/botw-np86-shops-transfers/pass_cost.json) | 109 | 8.27 | 6.12 | 2.32 | 0.92 | 56.7% |
| [np89](results/trace/botw-np89-shops-samples/pass_cost.json) | 109 | 8.42 | 5.53 | 2.68 | 1.50 | 53.5% |

For np89, the five-attachment target had a median of 8.68 ms and
the square target 5.56 ms. They were present in every measured interval.
The 64×64 passes were present in only 65 of 109 intervals but reached
4.13 ms at the 90th percentile across all 109. This makes their draw
count and vertex workload worth checking alongside the two main targets.
The [depth test](#kakariko-depth-passes-and-image-downloads-2026-12-12)
already showed that reducing the number of pass boundaries alone
did little to improve frame times.

To reproduce the attribution, put the NDK’s `llvm-readelf` and
`llvm-symbolizer` on PATH. Run
`python3 -I tools/atrace/pass_cost.py ATOM LIBRARY TRACE` with the
driver trace, its adjacent `.stk` file, the matching unstripped Eden
library and the simultaneous Eden event file. The [tests](tools/atrace/test_pass_cost.py)
exercise reused addresses, partial capture edges, ambiguous sequences,
overlapping slots and missing dependencies.

## Kakariko draw calls and vertex inputs (2026-12-12)

I traced a walk along the shops with [np93](eden/experiments/np93.patch)
at 1× handheld, NCE and the saved 6g driver. The first seven-second
trace filled the event buffer after 6.76 seconds. I discarded that
recording. A new six-second capture used 913,758 of 1,048,576 entries
and covered 165 complete composition intervals. All 165 had the
[1024×576 scene targets and 1280×720 output](results/trace/botw-np93-shops-draws/scene.json).

The [shader and draw counts](results/trace/botw-np93-shops-draws/draw_work.json)
and [job timings](results/trace/botw-np93-shops-draws/pass_cost.json)
below use the three seconds recorded by both tracers. I matched 82
intervals and used 81 with complete timing for every render pass.
An input here is one index, or one vertex for a nonindexed draw,
multiplied by the instance count. A repeated index counts again.
All 4,745 guest draw calls per interval were direct, and 99.9% of
the inputs were indexed.

| Render area and attachments | Intervals present | Calls per interval | Inputs per interval | Observed vertex and tiling ms per interval |
|---|---|---|---|---|
| 720×720, one | 81 | 1,792 | 2,008,643 | 5.54 |
| 1024×576, five | 81 | 1,812 | 1,531,782 | 8.75 |
| 64×64, two | 49 | 224 | 173,737 | 1.28 |
| 1024×576, six | 81 | 194 | 152,353 | 1.61 |
| 512×288, two | 81 | 98 | 19,628 | 2.58 |
| All measured passes | 81 | 4,745 | 3,978,497 | 25.51 |

The scene and depth passes in the first two rows account for **76.0%
of calls, 89.0% of inputs and 56.0% of observed vertex and tiling
time** in matched passes. In the 49 intervals with 64×64 draws, those
passes had a median of 276,600 inputs and a maximum of 377,427.
The correlation between their input count and observed slot time
was weak (Pearson r = 0.14). The [timing limitations](#where-the-vertex-and-tiling-work-goes)
still apply. The 512×288 passes with two attachments occupied the
slot for 2.58 ms despite their small input count.

No direct draw with nonzero inputs wrote an entire generic vertex
output slot that the fragment stage left unread. There were no
intermediate shader stages or transform feedback on those draws.
This compares Eden's guest shader metadata at whole-slot granularity.
It cannot tell which individual components the GPU compiler kept.

The [Mali hardware counters](results/trace/botw-np93-shops-draws/hardware.json)
cover 29 complete 200 ms samples within the longer Eden trace,
5.810 seconds with 160 composition starts. Per composition they
recorded about 1.32 million triangles, 3.63 million vertex-cache hits
and 318,000 misses. The hardware issued about 318,000 position
shading requests and 118,000 varying shading requests. These counters
cover the whole device, with other GPU clients included. The window
starts and ends at counter samples, so these ratios can include work
from neighboring frames.

The first [20-second walk](shots/botw-np93-shops-draws-trace-end.png)
averaged 27.64 fps. The [second](shots/botw-np93-shops-draws-walk-end.png)
averaged 27.49 fps with CPU sampling active for part of it. These are
diagnostic runs. The five-second thermal checks reached CPU status 3
twice, with a peak of 87.4 °C. The next comparisons started below
35.6 °C on the case sensor.

To repeat the analysis, apply np93 to the saved np81 source. Use the
same three arguments as [pass_cost.py](tools/atrace/pass_cost.py)
for `python3 -I tools/atrace/draw_work.py ATOM LIBRARY TRACE`.
Each direct draw sets bit 15 of its event number. Bits 14, 13 and
12 identify indexed draws, fragment demotion and intervening stages
or feedback. Bits 0–5 and 6–11 count written and unread generic
slots. The phase field holds instances and the argument holds the
full vertex or index count. Event 4096 marks indirect calls and 4097
rejects an overflowing instance count. An open pass can close inside
the next composition before the applet capture. Its draws count in
the interval where they were recorded. Use
`python3 -I tools/malicnt/window.py COUNTERS TRACE` with a concurrent
`malicnt` capture. Keep the raw recordings local.

## Kakariko command processing (2026-12-12)

In the [np93 CPU samples](results/trace/botw-np93-shops-draws/symbols.txt),
I used the unstripped build and followed inline locations to the first
Eden source line. Of 2,887 samples on the thread that processes GPU
commands, 293 landed in the DMA decoder and 97 in the line that marks
Maxwell register changes. The latter includes inlined assignments to
a 256-bit flag set. Eden commit `af554c0ba` documents a BotW rendering
bug when identical register values did not mark their dependencies.
Both paths in this test preserve those writes.

The [np94 experiment](eden/experiments/np94.patch) applies two changes
independently of the np93 instrumentation.

* The decoder collects a run of consecutive register writes that
  only append to the pending list. It stops at the packet boundary,
  the end of the available span or a method that must execute.
* While draining the list, Eden writes registers in the same order
  and uses both renderer tables to combine their flags. It publishes
  the combined set before executing the next method. The Android
  compiler used 128-bit vector OR instructions here.

[Two host tests](eden/experiments/test_command_batch.py) compare 20,000
randomized command packets and 10,000 lists of register writes with the
ordinary paths, under AddressSanitizer and UndefinedBehaviorSanitizer.
They cover split packets, channel changes, duplicate writes, the four
shadow RAM modes and flag numbers 0 and 255.

I ran two 20-second walks per launch on np94 without profiling. The
controller made the same three turns, including a 0.37 s final turn.

| Setting | Starting case °C | Walk 1 | Walk 2 | Combined fps | On time | p99 ms | Longest ms |
|---|---|---|---|---|---|---|---|
| [Both changes](shots/botw-np94-shops-batch-a-r1-pre.png) | 35.46 | 27.21 | 26.99 | 27.10 | 77.6% | 50.02 | 66.65 |
| [Both off](shots/botw-np94-shops-single-a-r1-pre.png) | 35.52 | 28.39 | 28.76 | 28.57 | 78.5% | 50.03 | 66.65 |

The control camera pointed farther right. The [control](shots/botw-np94-shops-single-a-r2-end.png)
also showed a different section of the road from the
[batched run](shots/botw-np94-shops-batch-a-r2-end.png) by the end.
The CPU thermal sensor reached status 3 during the second control walk.
The difference cannot be attributed entirely to the setting. There was
no evidence to adopt either change or replace the four-walk score of
**27.47 fps**.

I removed both experiments. Android would not accept the lower version
code of np92, so I rebuilt the saved source as np95. Both the unstripped
library and the library packaged in the APK matched np81 byte for byte.
I verified the original saves and profiles after installation.

## Kakariko shader constant writes (2026-12-12)

The [CPU profile](results/trace/botw-np93-shops-draws/symbols.txt)
included `prepare_push_uniforms` in 23.6% of the 1,627 samples from
VulkanWorker. This includes time in its callees. PanVK fills in
32-bit values for the GPU's fast access uniform (FAU) table. On
the G77, the ordinary path reads a 64-bit slot, replaces half of
it and writes the slot back for each constant or relocated word.

The [experimental driver](panvk/experiments/6g-fau.patch) copies
the compiler's contiguous words after the driver prefix, then fills
each relocated word with a single 32-bit write. It leaves the
shader code and the GPU gather path intact. The [host test](panvk/experiments/test_fau.py)
compares the two implementations over 41,925 layouts with three
adjacent repetitions per case. It checks odd boundaries, padding,
mixed constants and relocations, and guard words under AddressSanitizer
and UndefinedBehaviorSanitizer.

### Comparing the views

The [scenery checker](harness/botw_kakariko_view.py) compares up to
24 grayscale patches around Link at four checkpoints, before and
after each 20-second walk. It requires a visible HUD and at least
five consistent matches. The reported displacement is a percentage
of screen width. Changes in position, shadows and parallax can
affect it. Use the images to check the route as well.

For example, running this from the repository root with Pillow and
NumPy on the two np94 launches shows scenery moving left by 11.75%,
11.25%, 11.00% and 13.25% of screen width. That helps explain why the
[command batching test](#kakariko-command-processing-2026-12-12)
could not isolate the effect of the setting.

```sh
python3 -I harness/botw_kakariko_view.py --walks \
  shots/botw-np94-shops-batch-a shots/botw-np94-shops-single-a
```

### Driver comparison

All four launches used the same driver binary, Eden RP4 np95, NCE, 1× handheld
and the same temporary Kakariko save. I checked the selected path
in the driver log. Three right-stick inputs of 1.35, 1.17 and 0.37 s
turned the camera down the road. The first launch started from the
installed pipeline cache. The three following launches each got a
fresh copy of the cache produced by the first. This makes the second
pair the better comparison. All launches used the same copy of
Eden's game shader cache.

| Path | Starting case °C | Walks (fps) | Combined fps | On time | p99 ms | Longest ms | ≥4 refreshes | GPU busy |
|---|---|---|---|---|---|---|---|---|
| [Direct A](shots/botw-np95-shops-direct-fau-a-r1-pre.png) | 35.58 | 27.86 / 27.44 | **27.65** | 80.1% | 50.01 | 66.65 | 7 | 92.5% |
| [Original A](shots/botw-np95-shops-control-fau-a-r1-pre.png) | 35.58 | 27.41 / 27.39 | **27.40** | 80.0% | 50.00 | 66.64 | 5 | 92.5% |
| [Original B](shots/botw-np95-shops-control-fau-b-r1-pre.png) | 35.52 | 27.56 / 27.36 | **27.46** | 79.8% | 50.00 | 66.64 | 4 | 92.5% |
| [Direct B](shots/botw-np95-shops-direct-fau-b-r1-pre.png) | 35.46 | 27.59 / 27.49 | **27.54** | 79.7% | 50.00 | 66.64 | 2 | 92.5% |

The first control launch included a short extra turn to line up
the camera. It overshot. Compared with Direct A, the scenery in
Original A moved 7.6–9.6% of screen width to the left. I then
reversed the order and allowed up to 3% initial displacement before
making any correction. Neither B launch needed one. The scenery in
[Original B](shots/botw-np95-shops-control-fau-b-r2-end.png) moved
2.75%, 1.00%, 1.25% and 3.00% left of
[Direct B](shots/botw-np95-shops-direct-fau-b-r2-end.png) at the four
checkpoints. The average difference fell from 0.25 to 0.08 fps.

I pooled the [SurfaceFlinger intervals](harness/frame_pacing.py)
over 80 seconds per setting. Frame pacing barely changed.

| Path | Intervals | Average fps | On time | Late by one refresh | ≥4 refreshes | Mean absolute timing error (ms) |
|---|---|---|---|---|---|---|
| Direct | 2209 | **27.59** | 79.9% | 402 | 9 | 3.422 |
| Original | 2197 | **27.43** | 79.9% | 414 | 9 | 3.425 |

The GPU ran at 836 MHz in the samples. All four launches reached
CPU thermal status 3, with peak readings of 86.3–87.9 °C. The HUD
was present in all 16 screenshots. I saw no broken scenery, bars or
missing characters in those images. The driver recorded no unresolved
uniform words, failed GPU jobs or device loss. The first control
reported two GPU gathers for ten words in total. The other three
launches reported none.

The closely framed pair differed by less than the variation between
walks on the same setting. Both modes had the same count of long
frames overall. I kept the original driver and the **27.47 fps**
release score. After each launch, I restored the original save,
profile and two Vulkan cache files and verified their contents.
The temporary driver was removed.

## Kakariko vertex shader constants (2026-12-12)

In the [draw trace](#kakariko-draw-calls-and-vertex-inputs-2026-12-12),
the scene and shadow passes account for most vertex inputs. I tested
an existing PanVK option that gives vertex shaders frequently used
constant buffer values in the fast access uniform table. This can
save GPU loads, at the cost of more work on the CPU before each draw.

The old shader cache key used one boolean for uniform promotion.
It could reuse the same key for fragment-only and vertex-plus-fragment
shaders. The [experimental driver](panvk/experiments/6g-ubo-stages.patch)
includes the complete mode in the key and logs the first populated table
in each stage. The build reproduced byte for byte after removing the
patch, rebuilding the original driver and reapplying the patch. It
uses the ordinary writes from the [previous test](#kakariko-shader-constant-writes-2026-12-12).

### Main road trial

Eden RP4 np95, NCE, 1× handheld, same temporary road save and original
pipeline cache at each launch. The driver log confirmed mode 2 with a
fragment table only, then mode 1 with both vertex and fragment tables.
Both launches started at the same case temperature. The GPU clock
samples stayed at 836 MHz. Each walk lasted 20 seconds.

| Path | Starting case °C | Walks (fps) | Combined fps | On time | p99 ms | Longest ms | ≥4 refreshes | GPU busy |
|---|---|---|---|---|---|---|---|---|
| [Fragment only](shots/botw-np95-shops-fragment-stages-a-r1-pre.png) | 35.52 | 27.44 / 27.06 | **27.25** | 77.8% | 50.05 | 66.65 | 7 | 91.5% |
| [Vertex and fragment](shots/botw-np95-shops-vertex-stages-b-r1-pre.png) | 35.52 | 28.76 / 28.29 | **28.52** | 82.3% | 49.99 | 66.64 | 1 | 87.7% |

A separate first attempt at mode 1 ended in a conversation with the
guard. The [HUD check](harness/botw_kakariko_hud.py) rejected it.
I excluded the entire launch. For the retry I reduced the final turn
from 0.37 to 0.31 s. That put the camera close to the control. The
[scenery check](harness/botw_kakariko_view.py) measured shifts of
2.875%, 1.0%, 1.125% and 1.0% of screen width across all four
checkpoints. Compare the last frames for [fragment only](shots/botw-np95-shops-fragment-stages-a-r2-end.png)
and [both stages](shots/botw-np95-shops-vertex-stages-b-r2-end.png).

Mean absolute timing error fell from 3.809 to 2.967 ms. Of 1,091
control intervals, 228 arrived late, compared with 160 of 1,142 using
both stages. The 99th percentile remained near 50 ms. The test still
falls short of steady 30 fps.

### Driver and thermal readings

Between the first and last five-second log samples inside the two
walks and their screenshot checks, PanVK resolved 36,446,221 words
in 45.078 s for fragment shaders and 416,806,135 words in 45.026 s
for both stages. That amounts to 0.809 and 9.257 million words per
second. No unresolved words or GPU gather dispatches appeared during
those intervals. Before the measured walks, the combined path used
five GPU gathers for 62 words. Neither run logged a guest fault, a
failed GPU job or device loss.

The control peaked at CPU thermal status 3 and 88.5 °C. The combined
path reached 90.75 °C and status 4 in one sample at the end of the
second walk. The next sample during sleep was at status 0. The case
sensor reached 47.8 and 48.5 °C respectively.

After 58 seconds asleep, the same Eden process [resumed](shots/botw-np95-shops-vertex-stages-b-sleep-after-1.png).
I saw no bands or missing scenery in the four wake-up screenshots.
A [separate walk after wake](shots/botw-np95-shops-vertex-stages-b-resume-end.png)
averaged **28.16 fps**, with 80.9% of frames on time and a longest
interval of 50.01 ms. I verified the original save, profile and
shader caches after both launches.

## Kakariko temperature limits and nightly builds 2026-12-13

I tried to extend the two-stage shader test to four consecutive walks.
The first two 20-second walks ran at [27.74](results/bench-botw-np95-shops-vs-road-a-r1-000526.json)
and [28.59 fps](results/bench-botw-np95-shops-vs-road-a-r2-000550.json).
Together they averaged **28.16 fps**, with 82.7% of frames on time
and a longest frame of 99.97 ms. Before the third walk the CPU sensor
reported 95.5 °C and thermal status 4. The guard sent Eden to the background.

I tightened the guard to check every two seconds and stop at 89.5 °C
on the CPU or thermal status 4. Adding direct shader constant writes
gave [28.09 fps on the first walk](results/bench-botw-np95-shops-vsf-road-a-r1-001322.json).
The guard stopped the second attempt at 90.3 °C and status 4.
I excluded the interrupted window and restored the driver, profile,
save and caches. Neither experiment qualifies for release.

The next comparison uses Eden master `e6bedeeef` and Mesa main
`cad5ef555`. The Android kbase fork is still at `cf70e02`.
The Mesa build retains Android's kbase Vulkan backend and parts of
its G77 compiler where the new interfaces differ. The tests will
compare each change separately at 1× handheld output.

## Nightly rebase controls 2026-12-13

I pinned the [Eden test build](eden/experiments/np96.md) and repeated
both scenes first with release np95. The Kakariko checkpoint uses a
temporary copy. The Grand Prix test runs the first race of Mushroom Cup
at 50cc on Mario Kart Stadium with 12 racers and Smart Steering enabled.
Both use 1× handheld output. BotW uses NCE and Mario Kart 1.0.0 falls
back to Dynarmic because of its address space. The tests measure
the frames Android presented. A single pass gives a comparison point
within the session. It does not replace the multi-run scores above.

| Game and driver | Measured fps | Combined fps | On time | p99 ms | Longest ms | GPU load |
|---|---|---|---|---|---|---|
| [Kakariko road](shots/botw-np95-shops-daily-a-r1-pre.png), 6g | [27.19](results/bench-botw-np95-shops-daily-a-r1-003310.json) | 27.19 | 77.39% | 66.64 | 66.64 | 92.7% |
| [Grand Prix](shots/mkgp-np95-daily-a-driving.png), 5m | [56.42](results/bench-mkgp-np95-daily-a-r1-003831.json) / [54.95](results/bench-mkgp-np95-daily-a-r2-003909.json) | 55.69 | 92.73% | 33.33 | 216.60 | 53.3% |

Kakariko ran for 20 seconds. Each Grand Prix window ran for 30 seconds.
A [bright track light](shots/mkgp-np95-daily-a-r1.png) crossed the
sampling box next to Mario. It accounts for the 83 white pixels in
that box. The start and [end](shots/mkgp-np95-daily-a-end.png) boxes
had no pure white pixels. Both games kept their HUD and the guard saw
no thermal stop. I verified the restored saves and shader caches.

## Nightly settings and cache changes 2026-12-13

The [first nightly build](eden/experiments/np96.md) reached
[Kakariko Village](shots/botw-np96-shops-daily-c-loaded.png). A 20-second
[walk](results/bench-botw-np96-shops-daily-c-r1-005109.json) averaged
**19.99 fps**, with 16.0% of frames lasting two refreshes. The 99th
percentile was 99.96 ms and the longest frame was 133.29 ms. I excluded
this run from the direct comparison. The camera stopped
[short of the reference](shots/botw-np96-shops-daily-c-r1-pre.png),
and shader compilation was still visible.

Three things changed with the same saved settings.

* The saved anisotropy value of 8 meant disabled on the release.
  Upstream dropped that choice, so the value was clamped to 16×.
  Scaling went from bilinear to nearest-neighbor and video decoding
  switched from the GPU to the CPU. The [np98 compatibility patch](eden/experiments/np98.patch)
  restores the old numeric filtering choices and both defaults.
* The Vulkan cache version rose from 17 to 19 and the directory moved.
  The release loaded 6,044 pipelines. The first nightly boot loaded
  zero, and the first walk loaded only 15. Both caches stay separate.
* Eden now assigned the CPU game threads a nice value of −16 in
  the title screen, compared with 0 on the release. The RP4 priority
  override was off for both BotW runs. Frame generation was off.

The [Mesa 27.0 development builds](panvk/experiments/mesa27/) are
separate from these emulator changes. Both source trees have been
reproduced from the saved patches and checked against the builds.

## Eden nightly with the original drivers 2026-12-13

I verified that np98 ran with anisotropic filtering disabled, bilinear
scaling, GPU video decoding and 1× handheld mode. BotW used NCE. Mario
Kart 1.0.0 requested NCE, but Eden detected an incompatible address
space and used Dynarmic on both builds. Frame generation was off.
Each title used its original PanVK build. The scores here
measure Android presentations after the HUD appeared.

| Game | Build | Measured fps | Pooled fps | On time | p99 ms | Longest ms | GPU |
|---|---|---|---|---|---|---|---|
| Kakariko 6g | [Release](shots/botw-np95-shops-daily-a-r1-pre.png) | 27.19 | 27.19 | 77.39% | 66.64 | 66.64 | 92.7% |
| Kakariko 6g | [np98](shots/botw-np98-shops-base-a-r1-pre.png) | [21.59](results/bench-botw-np98-shops-base-a-r1-005753.json) | 21.59 | 31.94% | 83.31 | 83.31 | 86.0% |
| Grand Prix 5m | [Release](shots/mkgp-np95-daily-a-driving.png) | 56.42 / 54.95 | 55.69 | 92.73% | 33.33 | 216.60 | 53.3% |
| Grand Prix 5m | [np98](shots/mkgp-np98-base-a-driving.png) | [56.82](results/bench-mkgp-np98-base-a-r1-010733.json) / [57.65](results/bench-mkgp-np98-base-a-r2-010810.json) | 57.24 | 95.66% | 33.33 | 66.65 | 63.0% |

The 20-second village walk matched the release camera within 3.5% of
the screen width at the start and 2.75% at the [end](shots/botw-np98-shops-base-a-r1-end.png).
The nightly loaded 1,278 pipelines after the previous attempt. The
overlay still showed a shader being built at the start. 230 of 432 frames
lasted three refreshes. During gameplay the CPU game threads and
Vulkan worker were on cores 4–7.

The first nightly race started with an empty cache. The release loaded
9,034 pipelines. Across the two 30-second windows the nightly gained
1.55 fps and avoided stalls over 100 ms. I saw two pure white pixels
in the [middle](shots/mkgp-np98-base-a-r1.png) kart sample and none
at the start or [finish of the measurement](shots/mkgp-np98-base-a-end.png).
The track and kart retained shading. The different lighting at each
point limits the comparison. Both titles passed the HUD check, save
verification and temperature guard.

The first Mesa test on BotW returned to the library before the title
screen. The crash was in shader preprocessing and was excluded from
timing. I tracked it to a cleared temporary variable location and rebuilt
both [driver profiles](panvk/experiments/mesa27/) to follow the copy into
the layer output. The build scripts verify the corrected source hashes.

## Grand Prix repeat and Mesa in Kakariko 2026-12-13

| Game on np98 | Driver | Measured fps | Pooled fps | On time | p99 ms | Longest ms | Over 100 ms | GPU |
|---|---|---|---|---|---|---|---|---|
| [Grand Prix repeat](shots/mkgp-np98-base-b-driving.png) | Original 5m | [58.35](results/bench-mkgp-np98-base-b-r1-012259.json) / [57.09](results/bench-mkgp-np98-base-b-r2-012337.json) | 57.72 | 96.54% | 33.33 | 83.30 | 0 | 61.2% |
| [Kakariko](shots/botw-np98-shops-mesa-b-r1-pre.png) | Mesa 27 6g | [21.87](results/bench-botw-np98-shops-mesa-b-r1-011600.json) | 21.87 | 36.07% | 99.72 | 166.61 | 1 | 89.7% |

The second 50cc Mario Kart Stadium race loaded 1,050 pipelines. The
[start](shots/mkgp-np98-base-b-driving.png) and [middle](shots/mkgp-np98-base-b-r1.png)
still showed shader compilation. Over four 30-second windows in two
races, the nightly averaged **57.48 fps** with 96.10% of frames at one
refresh. The middle sample contained 20 white pixels in the kart region.
The [last](shots/mkgp-np98-base-b-end.png) contained none. I could
distinguish the shaded surfaces of the kart and track in all three.

The [repaired 6g](panvk/experiments/mesa27/) loaded 1,356 pipelines in
BotW. The log confirmed PanVK 26.99.99. The village camera differed
from the release control by 3.5% of the screen width at the start and
4.75% at the [end](shots/botw-np98-shops-mesa-b-r1-end.png). The houses,
trees, people and lighting were present. The new driver gained 0.28 fps
over 6g on the same nightly in one walk but missed the release by 5.32 fps.
Both tests finished without a detected GPU fault or thermal stop. The
save and original shader files passed verification after each run.

## Grand Prix with both nightly builds 2026-12-13

| Grand Prix on np98 | Driver | Measured fps | Pooled fps | On time | p99 ms | Longest ms | Over 100 ms | GPU |
|---|---|---|---|---|---|---|---|---|
| [Race 1](shots/mkgp-np98-mesa-a-driving.png) | Mesa 27 5m | [57.95](results/bench-mkgp-np98-mesa-a-r1-013144.json) / [58.29](results/bench-mkgp-np98-mesa-a-r2-013222.json) | 58.12 | 97.42% | 33.33 | 83.31 | 0 | 61.2% |
| [Race 2](shots/mkgp-np98-mesa-b-driving.png) | Mesa 27 5m | [58.05](results/bench-mkgp-np98-mesa-b-r1-014009.json) / [56.55](results/bench-mkgp-np98-mesa-b-r2-014047.json) | 57.30 | 95.99% | 33.33 | 116.63 | 1 | 61.5% |

Over 120 seconds per driver on np98, Mesa 27 averaged **57.71 fps**
and 96.71% on time. The original driver averaged **57.48** and 96.10%.
The 0.23 fps gap is smaller than the swing between races. The new driver
had one pause over 100 ms. Its first race loaded 1,234 pipelines and
still showed 51 shaders building at the start. The second loaded 2,252.
The kart region in six samples had no pure white pixels. The [night
section](shots/mkgp-np98-mesa-b-r1.png) and [daylight](shots/mkgp-np98-mesa-a-end.png)
retained shading. This is a spot check across different camera positions.
Both races finished the timed windows without a GPU fault or guard stop.

### Timing difference found in the logs

All np98 runs above used **Boost** for the emulated GPU timing. The new
Eden changed which section of the INI file it reads. The release used
Normal for BotW and High for Mario Kart. The [comparison tool](harness/compare_settings.py)
identified this difference on all six np98 captures above. The physical
GPU sampled at 836 MHz. The two-driver comparisons within np98 used
the same timing setting. The release-to-nightly comparisons above
include this change. The following tests use [matched timing](eden/experiments/np96.md#matching-the-timing-values-games-see).

## Kakariko with matching GPU timing 2026-12-13

I set System.fast_gpu_time to Normal in the temporary BotW profiles
and verified the applied setting. [All 120 shared settings](harness/compare_settings.py)
matched the release. The physical GPU stayed at 836 MHz. All three
measurements used the same 20-second road walk and 1× handheld output.
BotW can change the scene resolution internally.

| Emulator and 6g driver | Pipelines loaded | Measured fps | On time | p99 ms | Longest ms | Frames ≥4 refreshes | GPU |
|---|---|---|---|---|---|---|---|
| [Release](shots/botw-np95-shops-daily-a-r1-pre.png) | 6,044 | [27.19](results/bench-botw-np95-shops-daily-a-r1-003310.json) | 77.39% | 66.64 | 66.64 | 6 | 92.7% |
| [Nightly Eden, original driver](shots/botw-np98-shops-time-base-a-r1-pre.png) | 2,657 | [24.14](results/bench-botw-np98-shops-time-base-a-r1-014757.json) | 55.07% | 83.31 | 99.96 | 34 | 83.7% |
| [Nightly Eden, Mesa 27](shots/botw-np98-shops-time-mesa-a-r1-pre.png) | 2,875 | [24.84](results/bench-botw-np98-shops-time-mesa-a-r1-015414.json) | 58.75% | 66.65 | 99.94 | 21 | 87.0% |

The camera differed from the release by at most 3.88% of the width
across the four new samples. The [original driver](shots/botw-np98-shops-time-base-a-r1-end.png)
and [Mesa 27](shots/botw-np98-shops-time-mesa-a-r1-end.png) both showed
the village and HUD. A villager crossed the first walk and the overlay
still showed compilation near its end. Both captures passed the temperature,
GPU error and save checks. The larger shader caches and different actors
make it difficult to isolate the 0.70 fps difference between drivers.
The release delivered 421 frames on cadence, compared with 266 and 292
on nightly Eden. These results favor keeping BotW on the release.

## Grand Prix with matching GPU timing 2026-12-13

The nightly used the same emulated GPU tick divisor of 512 as the
release. All 120 shared settings matched. Each race has two 30-second
windows at Mario Kart Stadium in the 12-kart, 50cc Grand Prix. The
sequence was Mesa 27, original driver, then Mesa 27 again.

| Emulator and 5m driver | Pipelines | Measured fps | Pooled fps | On time | p99 ms | Longest ms | Over 100 ms | GPU |
|---|---|---|---|---|---|---|---|---|
| [Release](shots/mkgp-np95-daily-a-driving.png) | 9,034 | [56.42](results/bench-mkgp-np95-daily-a-r1-003831.json) / [54.95](results/bench-mkgp-np95-daily-a-r2-003909.json) | 55.69 | 92.73% | 33.33 | 216.60 | 1 | 53.3% |
| [Nightly, Mesa 27](shots/mkgp-np98-time-mesa-a-driving.png) | 2,394 | [58.82](results/bench-mkgp-np98-time-mesa-a-r1-020043.json) / [58.15](results/bench-mkgp-np98-time-mesa-a-r2-020121.json) | 58.49 | 97.83% | 33.33 | 99.97 | 0 | 61.0% |
| [Nightly, original driver](shots/mkgp-np98-time-base-a-driving.png) | 2,513 | [58.05](results/bench-mkgp-np98-time-base-a-r1-020850.json) / [57.22](results/bench-mkgp-np98-time-base-a-r2-020927.json) | 57.64 | 96.21% | 33.33 | 66.65 | 0 | 63.2% |
| [Nightly, Mesa 27 again](shots/mkgp-np98-time-mesa-b-driving.png) | 2,619 | [57.92](results/bench-mkgp-np98-time-mesa-b-r1-021722.json) / [58.62](results/bench-mkgp-np98-time-mesa-b-r2-021759.json) | 58.27 | 97.51% | 33.32 | 133.30 | 1 | 60.2% |

The two Mesa 27 races averaged **58.38 fps** over 7,007 frames and
97.67% arrived in one refresh. That is 1.62 fps shy of 60. The original
driver on nightly Eden averaged 0.74 fps less and had the shortest
worst frame. The result is promising for Mario Kart. A single control
race included a 217 ms stall, so I would not assume the full 2.69 fps
difference will persist.

The [first night section](shots/mkgp-np98-time-mesa-a-r1.png) showed
small highlights at the right wheel. There were 17 pure white pixels
in the sampled area. I saw no broad white patch on the kart in the
[repeat](shots/mkgp-np98-time-mesa-b-r1.png) or its [daylight
section](shots/mkgp-np98-time-mesa-b-end.png). None of these runs
triggered a thermal stop or a detected GPU fault.

I restored the release as np99. All 1,261 APK entries outside the
manifest matched np95 byte for byte. Only the version code changed
in the decoded manifest. The 170 original configuration, shader and
user save files matched their SHA-256 digests. I backed up the five
files created by the nightly cache and verified each copy before
removing those files from the device.

## Release repeat and driver-only tests 2026-12-13

| Game on np99 | Driver | Measured fps | Pooled fps | On time | p99 ms | Longest ms | Over 100 ms | GPU |
|---|---|---|---|---|---|---|---|---|
| [Kakariko](shots/botw-np99-shops-mesa-a-r1-pre.png) | Mesa 27 6g | [27.46](results/bench-botw-np99-shops-mesa-a-r1-022503.json) | 27.46 | 79.45% | 50.00 | 66.64 | 0 | 90.9% |
| [Grand Prix](shots/mkgp-np99-base-b-driving.png) | Original 5m | [57.52](results/bench-mkgp-np99-base-b-r1-023537.json) / [57.19](results/bench-mkgp-np99-base-b-r2-023615.json) | 57.35 | 95.73% | 33.33 | 116.62 | 1 | 57.5% |

All 121 settings checked on the restored release matched the np95
controls. Kakariko loaded 6,044 pipelines, with a view offset of 3.25%
at the start and 5.25% at the [end](shots/botw-np99-shops-mesa-a-r1-end.png).
It gained 0.27 fps against the fresh control and finished within 0.01
of the earlier 27.47 fps average on the original driver. The single
walk gives little reason to switch drivers for BotW.

With the original 9,034-pipeline cache and new 5m driver, Mario Kart
was still compiling graphics pipelines when the temperature guard
sent Eden to the background at 89.97 °C. The CPU peaked at 92.34 °C
and status 4 before cooling. The Android surface was gone when the
present thread tried to use it, and Eden aborted with
`VK_ERROR_INITIALIZATION_FAILED`. I excluded the attempt and verified
the original files. This is a startup issue with the full cache. There
is no timed race result for that attempt.

The [second control](shots/mkgp-np99-base-b-end.png) with the original
driver used the same cache. The CPU peaked at 77.4 °C during startup
and 84.9 °C overall. Across two races, one before the upgrade and one
after restoring the same code, the release averaged **56.52 fps** with
94.25% of frames on time. Both nightly builds together delivered
**58.38 fps** and 97.67%, a gain of **1.86 fps** and 3.42 percentage
points. Their longest frame was 133.30 ms against 216.60 ms on the
release. These are four 30-second windows per combination. Shader
cache sizes and traffic differ between builds and races.

## Nightly comparison and release decision 2026-12-13

**Keep the release on the device.** The Eden rebase and the two Mesa 27
driver builds are available for further testing. The clearest gain is in
Mario Kart with both updates. BotW is faster and smoother on the release.
Neither game reached its target.

| Emulator | Driver | Grand Prix fps | At 60 fps cadence | Kakariko fps | At 30 fps cadence |
|---|---|---|---|---|---|
| Release | Original | 56.52 | 94.25% | 27.19 | 77.39% |
| Release | Mesa 27 | 57.40¹ | 95.86% | 27.46 | 79.45% |
| Nightly | Original | 57.64 | 96.21% | 24.14 | 55.07% |
| Nightly | Mesa 27 | **58.38** | **97.67%** | 24.84 | 58.75% |

¹ **Mario Kart with the release and Mesa 27 failed at startup with
the established cache.** The average uses the two successful attempts
with an empty cache and the 911 pipelines created during that race.
The original driver on the release loaded 9,034 pipelines. This
difference limits what we can attribute to the driver.

Mario Kart samples are two 30-second windows per race, pooled by frame
time across two races per combination except nightly Eden on the original
driver, which ran once at matched timing. Kakariko is one 20-second
walk per combination. Use the [race](#grand-prix-with-matching-gpu-timing-2026-12-13),
[village](#kakariko-with-matching-gpu-timing-2026-12-13) and
[release](#release-repeat-and-driver-only-tests-2026-12-13) notes for
the individual measurements. The early Boost runs are excluded. All
rows use 1× handheld output, the original game timing and no generated
frames. BotW can vary its internal resolution. The 36-game table retains
the release results.

### Mario Kart with an isolated cache on np99

| Original emulator and Mesa 27 5m | Measured fps | Pooled fps | On time | p99 ms | Longest ms | Over 100 ms | GPU |
|---|---|---|---|---|---|---|---|
| [Empty](shots/mkgp-np99-mesa-cold-b-driving.png) | [56.82](results/bench-mkgp-np99-mesa-cold-b-r1-024358.json) / [57.45](results/bench-mkgp-np99-mesa-cold-b-r2-024436.json) | 57.14 | 95.45% | 33.33 | 99.98 | 0 | 57.0% |
| [911 pipelines](shots/mkgp-np99-mesa-warm-c-driving.png) | [58.19](results/bench-mkgp-np99-mesa-warm-c-r1-025211.json) / [57.12](results/bench-mkgp-np99-mesa-warm-c-r2-025249.json) | 57.65 | 96.27% | 33.33 | 166.62 | 1 | 56.9% |

I moved the original cache aside for each launch. The second launch
used a verified copy from the first race. Startup CPU peaks fell to
65.66 and 66.56 °C. Both races finished the timed windows below the
guard limit. The [first](shots/mkgp-np99-mesa-cold-b-r1.png) and
[second](shots/mkgp-np99-mesa-warm-c-r1.png) night samples show track
lights and reflections, and the [daylight sample](shots/mkgp-np99-mesa-warm-c-end.png)
retains shading on the kart. The cameras and items differ. These checks
cannot establish that every bright highlight is correct.

The installed release APK, the 170 original files and the game profiles
passed the final checks. I removed the temporary driver archives and
restored both original caches. The Retroid was asleep with thermal
status zero. The [Eden patches](eden/experiments/np96.md) and [Mesa
build recipe](panvk/experiments/mesa27/) reproduce the test sources.
The Android kbase fork had not advanced, so the driver combines Mesa
main with the retained Android kbase and G77 code.

## Grand Prix with an 8 microsecond idle wait 2026-12-13

I tested a shorter version of the [32 µs wait](#mario-kart-per-game-idle-wait-over-90-seconds-2026-12-12)
in a temporary Mario Kart profile. The release emulator np99 loaded
9,034 pipelines on PanVK 5m. I verified the 8 µs limit in the log,
along with the 16,384 mutex limit, original GPU timing and 1× handheld
output. The three game threads remained at nice −4.

| Mario Kart Stadium, 50cc | Measured fps | Pooled fps | One refresh | p99 ms | Longest ms | GPU |
|---|---|---|---|---|---|---|
| [8 µs](shots/mkgp-np99-idle8-a-driving.png) | [57.85](results/bench-mkgp-np99-idle8-a-r1-030129.json) / [57.75](results/bench-mkgp-np99-idle8-a-r2-030206.json) | 57.80 | 96.54% | 33.33 | 99.97 | 61.1% |

The two [release controls](#release-repeat-and-driver-only-tests-2026-12-13)
with no wait averaged 56.52 fps. This single race gained 1.28 fps.
The CPU peaked at 82.88 °C, skin at 48.63 °C, with no guard stop.
I saw no broad white patches in the [night section](shots/mkgp-np99-idle8-a-r1.png)
or [daylight](shots/mkgp-np99-idle8-a-end.png). The profile and save
returned to their original contents.

### Where the game threads waited

I replayed the earlier nine-second [scheduler capture](#cpu-scheduling-later-in-mario-kart-stadium-2026-12-12)
through [dispatch.py](tools/edentrace/dispatch.py) with `--windows`.
The original summary reproduced exactly. The [new counts](results/trace/mkgp-np72-late-a-r1/wake-windows.json)
group requests by time from switch-out to wake request. The cells
show total milliseconds from the request to the next dispatch, excluding
preemptions.

| Game thread | 0–8 µs | 9–16 µs | 17–32 µs | 33–50 µs | Above 50 µs |
|---|---|---|---|---|---|
| CPUCore_0 | 61.8 | 36.9 | 119.0 | 54.3 | 190.7 |
| CPUCore_1 | 76.7 | 60.8 | 223.1 | 149.7 | 326.5 |
| CPUCore_2 | 84.2 | 69.5 | 202.1 | 100.8 | 660.0 |

For sleeps of 17–32 µs, the last two threads frequently moved between
CPUs on wakeup (42.2% and 47.5%). They also accumulated the most
dispatch delay. This suggests testing a longer wait on those two
threads. The capture includes sleep sites outside the idle loop. The
delays can overlap, so the cells do not predict a speedup.

## Separating Mario Kart game and graphics priorities 2026-12-13

I kept the release renderer, 5m driver, 9,034 pipelines and original
Mario Kart profile. The [np100 experiment](eden/experiments/np100.patch)
only changes scheduling when `debug.eden.rp4_sched` is set. I cleared the
property after each run and checked actual thread priorities at the start
and end of the race. These trials used zero idle wait. All timings
include stalls.

* `night` requests nice −16 for the four emulated CPU cores, GPU and
  Vulkan worker, and −4 for the presentation and fence threads. These
  match the observed priorities for those roles on nightly Eden. The
  upstream scheduler also changes other threads and CPU placement.
* `game` only requests nice −16 for the first three game threads.
  The original release requests −4 for those three. The fourth core
  and the graphics threads remained at nice 0 with this test.
* Run [the host check](eden/experiments/test_np100.py) with
  `EDEN_SRC` set to the np100 checkout. Launch without the property to
  leave the release behavior unchanged.

| 50cc Grand Prix | Two 30 s samples | Pooled fps | One refresh | p99 ms | Longest ms | Over 100 ms | GPU |
|---|---|---|---|---|---|---|---|
| [Game and graphics](shots/mkgp-np100-night-a-driving.png) | [53.92](results/bench-mkgp-np100-night-a-r1-030952.json) / [52.32](results/bench-mkgp-np100-night-a-r2-031030.json) | 53.12 | 91.56% | 33.34 | 566.48 | 7 | 53.8% |
| [Game only A](shots/mkgp-np100-game-a-driving.png) | [59.05](results/bench-mkgp-np100-game-a-r1-031816.json) / [59.49](results/bench-mkgp-np100-game-a-r2-031852.json) | 59.27 | 98.93% | 33.32 | 50.00 | 0 | 60.6% |
| [Game only B](shots/mkgp-np100-game-b-driving.png) | [57.89](results/bench-mkgp-np100-game-b-r1-032648.json) / [57.49](results/bench-mkgp-np100-game-b-r2-032725.json) | 57.69 | 97.89% | 33.32 | 383.21 | 4 | 57.7% |

Pooling the two game-only races gave **58.48 fps** against the
[release controls](#release-repeat-and-driver-only-tests-2026-12-13)
at 56.52. Of 7,019 intervals, 111 were late. The four longest delays
cost 55 of the 185 extra refreshes. The CPU peaked at 84.94 and
86.70 °C in the two races. No GPU fault or guard stop occurred.
The [curved track](shots/mkgp-np100-game-a-r1.png), [reflections](shots/mkgp-np100-game-b-r1.png)
and [lap two](shots/mkgp-np100-game-b-end.png) were visible.
I excluded the broader priority change from release consideration
because of the lower average and the half-second hitch.

## Combining game thread priority with an 8 microsecond wait 2026-12-13

I used the [np100 game setting](#separating-mario-kart-game-and-graphics-priorities-2026-12-13)
and set `[Cpu] rp4_idle_us=8` only for Mario Kart. At both ends of each
race, the three game threads ran at nice −16. The other tracked threads
ran at nice 0. Of 121 settings checked against the original release,
only the idle wait differed. Both launches used PanVK 5m, 1× handheld
output and the original cache with 9,034 pipelines.

| Mario Kart Stadium, 50cc | Two 30 s samples | Pooled fps | One refresh | p99 ms | Longest ms | Over 100 ms | GPU |
|---|---|---|---|---|---|---|---|
| [A](shots/mkgp-np100-game-idle8-a-driving.png) | [59.25](results/bench-mkgp-np100-game-idle8-a-r1-033522.json) / [59.52](results/bench-mkgp-np100-game-idle8-a-r2-033600.json) | 59.39 | 99.19% | 16.70 | 116.62 | 1 | 60.5% |
| [B](shots/mkgp-np100-game-idle8-b-driving.png) | [59.35](results/bench-mkgp-np100-game-idle8-b-r1-034332.json) / [59.89](results/bench-mkgp-np100-game-idle8-b-r2-034410.json) | 59.62 | 99.50% | 16.69 | 99.97 | 0 | 58.3% |

The four driving windows averaged **59.50 fps**. Only 47 of 7,142 frames
missed a refresh. The late frames cost 62 extra refreshes, down from 185
at the same priority with no wait. Against the [release controls](#release-repeat-and-driver-only-tests-2026-12-13)
at 56.52 fps and 94.25% on time, this is a gain of 2.98 fps and 5.09
percentage points. These are short, separate launches. Traffic varies
between races. The four windows include every recorded hitch.

The [first race](shots/mkgp-np100-game-idle8-a-r1.png) caught bright sparks
during a collision. The [repeat](shots/mkgp-np100-game-idle8-b-r1.png)
shows the illuminated curb and shading on the kart. Color gradients are
visible on [lap two](shots/mkgp-np100-game-idle8-b-end.png). The samples
cannot rule out clipping elsewhere. Neither run hit a thermal stop or a
logged GPU fault. I restored the original saves, cache and profile after
each run.

## Testing a longer idle wait on two cores 2026-12-13

The [wake-up timings](#grand-prix-with-an-8-microsecond-idle-wait-2026-12-13)
suggested that two of the guest threads might benefit from waiting a
little longer before sleeping. The [np102 patch](eden/experiments/np102.patch)
applies to np99 and includes the np100 scheduling experiment. I used
`debug.eden.rp4_sched=game` with `rp4_idle_us=32`. The first game
thread waited up to 8 µs and the next two up to 32 µs. The system
thread stayed outside the loop. The [host test](eden/experiments/test_np102.py)
checks these limits and interrupt handling.

| 12 karts, 50cc | Two 30 s samples | Pooled fps | One refresh | p99 ms | Longest ms | Over 100 ms | GPU |
|---|---|---|---|---|---|---|---|
| [Split wait](shots/mkgp-np102-game-split32-a-driving.png) | [58.99](results/bench-mkgp-np102-game-split32-a-r1-035150.json) / [59.79](results/bench-mkgp-np102-game-split32-a-r2-035228.json) | 59.39 | 99.27% | 16.70 | 99.96 | 0 | 62.0% |

This run used the same driver, 9,034 pipelines, GPU timing, resolution
and priorities as the [8 µs pair](#combining-game-thread-priority-with-an-8-microsecond-wait-2026-12-13).
The 26 late frames cost 38 refreshes. The run finished without a thermal
stop. [Track lighting](shots/mkgp-np102-game-split32-a-r1.png) and
[shading on lap two](shots/mkgp-np102-game-split32-a-end.png) remained
visible. The result fell within the range of the simpler setting, so I
kept one wait value for all three threads in the release candidate.

## Guest scheduling release checks 2026-12-13

The [np104 candidate](eden/experiments/np104.patch) moves the priority
request into the existing `rp4_guest_priority` option. It has no scheduler
test property. I verified nice −16 on the first three cores at the start
and end of the two races. The fourth core, GPU and graphics workers kept
nice 0. The profile adds an 8 µs wait. The 120 other settings matched
the original release. The driver and 9,034 cached pipelines were unchanged.

| Flagged launch | Two 30 s samples | Pooled fps | One refresh | p99 ms | Longest ms | Over 100 ms |
|---|---|---|---|---|---|---|
| [A](shots/mkgp-np104-idle8-a-driving.png) | [59.05](results/bench-mkgp-np104-idle8-a-r1-040007.json) / [59.49](results/bench-mkgp-np104-idle8-a-r2-040045.json) | 59.27 | 99.04% | 16.70 | 149.95 | 1 |
| [B](shots/mkgp-np104-idle8-b-driving.png) | [58.39](results/bench-mkgp-np104-idle8-b-r1-040824.json) / [59.85](results/bench-mkgp-np104-idle8-b-r2-040903.json) | 59.12 | 98.79% | 33.32 | 99.97 | 0 |

These four windows averaged **59.19 fps**, with 98.92% of frames on
time. The game reached lap two on [both](shots/mkgp-np104-idle8-a-end.png)
[launches](shots/mkgp-np104-idle8-b-end.png). No thermal stop occurred.
Both logs contained one unmapped 4 KiB device read of the same page,
42.37 and 42.76 seconds after Eden started. The reads arrived during
startup, before the driving samples. Eden fills an unmapped read with
zeros. The visual impact is unknown. I flagged both launches and left
them out of the published game score.

## Tracking the Mario Kart startup read 2026-12-13

Across [11 launches](results/trace/mkgp-startup-20261213/summary.json)
with the higher priority and 8 µs idle wait, three logs contained a
single unmapped 4 KiB device read each. Two came from [np104](#guest-scheduling-release-checks-2026-12-13).
The other occurred at 42.71 seconds on the page immediately following
the first one. That test stopped at the menu. A race was unnecessary
to trigger the issue. Instrumentation varied across launches.

* np106 showed repeated maps and releases of the same page near the
  time of the error. The map size was 256 KiB and the unmapped portion
  covering this page was 172 KiB.
* On np108 I resolved a successful read on the original page to
  `BindHostIndexBuffer`, `MappedUploadMemory` and `ReadBlockUnsafe`.
  The release went through `IocFree`, `FreeHandle`, `UnmapHandle` and
  `HeapMapper::Unmap`. I did not obtain the full stack for a failing read.
* np110 recorded 22 overlapping direct draws in each of three launches.
  All 66 used 16-bit indices starting at index zero. Four per launch
  extended into the next page. Skipping unused leading indices would
  have saved nothing in these draws. All 66 bindings had a valid page
  when checked.

The timing suggests a guest release could overtake the graphics thread.
These traces alone cannot establish that ordering. The next test lets
the graphics thread finish already submitted commands before NvMap frees
the guest handle. It leaves the unmapped-read error and fallback visible.

## First check of the pending graphics work 2026-12-13

In np112, raising the game thread priority also enables a short wait
during guest NvMap release. If there are queued graphics commands, the
service thread waits for the last one already submitted. It takes no
NvMap or submission lock during the wait. It stops on shutdown or after
an 8 ms deadline check. The separate 8 µs idle wait is unchanged.

The first completed wait was logged at 42.015 seconds. The log showed
no timeout or unmapped read. The [race](shots/mkgp-np112-idle8-a-driving.png)
used nice −16 on the three game threads, the 5m driver and all 9,034
pipelines. The [first 30 seconds](results/bench-mkgp-np112-idle8-a-r1-044448.json)
averaged 58.79 fps. The [second sample](results/bench-mkgp-np112-idle8-a-r2-044525.json)
averaged 59.65 fps. Together they averaged **59.22 fps**, with 98.96%
at one refresh. The longest pause was 166.61 ms and p99 was 33.31 ms.
The [banked turn](shots/mkgp-np112-idle8-a-r1.png) and
[lap two](shots/mkgp-np112-idle8-a-end.png) showed track lighting
and reflections. A single successful launch does not prove that the
intermittent read is fixed.

## Grand Prix on Eden RP4 np112 2026-12-13

I repeated the [first race](#first-check-of-the-pending-graphics-work-2026-12-13)
on Mario Kart Stadium, 50cc with 12 karts. Both races used two
30-second windows, with a screenshot in between. The emulator used
the original PanVK 5m driver, all 9,034 cached pipelines, 1× handheld
output and the same guest GPU timing as the [controls](#release-repeat-and-driver-only-tests-2026-12-13).
The game uses Dynarmic. The clocks and settings check showed 836 MHz
on the GPU and one changed setting out of 121, `rp4_idle_us=8`.
The release code changed the game thread priority and the handling of
NvMap frees. No frames were generated.

| Launch | Measured fps | Combined fps | One refresh | p99 ms | Longest ms | Over 100 ms |
|---|---|---|---|---|---|---|
| [A](shots/mkgp-np112-idle8-a-driving.png) | [58.79](results/bench-mkgp-np112-idle8-a-r1-044448.json) / [59.65](results/bench-mkgp-np112-idle8-a-r2-044525.json) | 59.22 | 98.96% | 33.31 | 166.61 | 1 |
| [B](shots/mkgp-np112-idle8-b-driving.png) | [58.45](results/bench-mkgp-np112-idle8-b-r1-045324.json) / [59.85](results/bench-mkgp-np112-idle8-b-r2-045403.json) | 59.15 | 99.38% | 16.69 | 399.88 | 1 |
| [Continuous 90 s](shots/mkgp-np112-idle8-steady-a-driving.png) | [59.56](results/bench-mkgp-np112-idle8-steady-a-r1-050913.json) | 59.56 | 99.33% | 16.69 | 66.66 | 0 |

**Matched comparison.** The first two launches averaged **59.19 fps**
including every stall, up 2.67 fps from 56.52. In the four measured
windows, 59 of 7,104 frames were late, compared with 390 of 6,784 on
the previous release. Pacing improved from 94.25% to **99.17%** on
time. The 99th percentile fell from 33.33 to 16.70 ms. Two frames in
each group lasted over 100 ms. The worst frame increased from 216.60
to 399.88 ms, about 18 seconds into the first window of race B.
The average and the worst pause both matter here. Mario Kart remains
below the 60 fps target.

**Continuous drive.** After cooling the case sensor to 32.98 °C,
I ran a separate 90-second capture with no screenshot breaks. The
earlier two launches started near 35.5 °C. The three successive
30-second portions averaged 59.15, 59.69 and 59.85 fps. Of 5,361
frames, 36 took more than one refresh. The guard recorded peaks of
85.33 °C for the CPU and 48.08 °C for the case. The [last frame](shots/mkgp-np112-idle8-steady-a-end.png)
shows lap two. This check did not cover a full race or cup.

**Stability and appearance.** The first completed NvMap wait appeared
42.01, 42.98 and 41.50 seconds after startup across the three launches.
The startup checks recorded no timeout. I found no unmapped read,
GPU fault or thermal stop. Three launches are too few to rule out a
repeat of the [earlier error](#tracking-the-mario-kart-startup-read-2026-12-13).
The [banked turn](shots/mkgp-np112-idle8-b-r1.png) and
[daylight check](shots/mkgp-np112-idle8-b-end.png) show the track
lights, reflections and shading. They cannot establish that all
highlights match a Switch.

The [game profile](configs/per-game-rp4/0100152000022000.ini) uses
the same 8 µs limit on all three game threads. [The patch](eden/rp4-tuning.diff)
includes the guest priority and the separate 8 ms deadline check for
NvMap. Host tests cover [priority fallback](eden/test_guest_priority.py)
and [pending submissions, timeouts and shutdown](eden/test_nvmap_wait.py).

## Kakariko check on Eden RP4 np112 2026-12-13

I loaded the temporary checkpoint and ran the same 20-second route
on the main road in Kakariko Village. The [start](shots/botw-np112-shops-verify-a-r1-pre.png)
and [end](shots/botw-np112-shops-verify-a-r1-end.png) passed the HUD
and camera checks. The shifts from the np95 reference were 3% and 2%
of the screen width. All 121 compared settings matched. Version 1.9.0
used NCE, the original 6g driver and 6,044 pipelines. All four CPU
threads kept nice 0, guest priority was off and the idle wait was zero.

| 1× handheld, no generated frames | fps | At two refreshes | p99 ms | Longest ms | GPU busy |
|---|---|---|---|---|---|
| [np112 road check](results/bench-botw-np112-shops-verify-a-r1-051525.json) | **27.64** | 81.19% | 50.00 | 66.65 | 92.0% |

The [fresh control and full nightly pair](#nightly-comparison-and-release-decision-2026-12-13)
measured 27.19 and 24.84 fps on this route. The new check is close
to the [four-walk release average](#kakariko-frame-waits-2026-12-12)
of 27.47 fps. I kept that multi-run figure in the table. No guest or
GPU fault appeared and the temperature guard did not stop the walk.
The output was 720p. The game can scale its own internal resolution.

**Release decision.** I kept np112 and the original drivers. The
full nightly rebase remains a separate experiment. I verified the
installed APK hash and compared the 170 files in the original and
final backups. Only the Mario Kart profile changed. The test saves,
temporary driver archives and test scheduling property are gone.
The library remains at 30 of 36.

## Mario Kart pauses before frame submission 2026-12-13

I traced two first laps on the retained np112 profile at 1× handheld
output, with PanVK 5m and all 9,034 pipelines. The first 30 seconds
of driving in each race were covered by the Eden event trace, Mali
counters and thread CPU timers. The counter sampler ran every 5 ms.
These measurements are diagnostic. The [untraced score](#grand-prix-on-eden-rp4-np112-2026-12-13)
remains 59.19 fps.

| Launch | Display fps | Longest display interval | Longest guest interval | GPU busy over 30 s | GPU busy inside longest guest interval |
|---|---|---|---|---|---|
| [A](shots/mkgp-np112-gaps-a-driving.png) | [58.95](results/bench-mkgp-np112-gaps-a-r1-052430.json) | 66.64 ms | [85.94 ms](results/trace/mkgp-np112-gaps-a-r1/guest-gaps.json) | 56.02% | 11.37% |
| [B](shots/mkgp-np112-gaps-b-driving.png) | [59.32](results/bench-mkgp-np112-gaps-b-r1-053043.json) | 83.31 ms | [97.00 ms](results/trace/mkgp-np112-gaps-b-r1/guest-gaps.json) | 57.15% | 14.95% |

There were 14 gaps of at least 50 ms between successive guest
`QueueBuffer` calls. One or more game threads used over 80% of a
core in 12 of those gaps. The median GPU activity across these gaps was
17.36%. In race B, a gap of 86.69 ms began 10.71 seconds into the
window. The first game thread used 97.61% of a core, with 9.29% GPU
activity. During the 97 ms gap all three game threads used more than
88% of a core. I did not capture another 400 ms pause.

The [analysis](tools/edentrace/guest_gaps.py) only uses complete
counter samples within each gap and requires the traces to cover
the entire display window. The minimum and mean sampled GPU clocks
were 836 MHz. The display and guest intervals are independent. Only
1,329 of 1,952 presentation calls in A could be paired by timestamp,
below the existing 95% threshold. The traces identify gaps before
submission. They do not explain every missed display refresh.

Both launches reached the [banked](shots/mkgp-np112-gaps-a-end.png)
[turn](shots/mkgp-np112-gaps-b-end.png). No thermal stop, GPU fault
or unmapped read appeared. I restored the original traces, saves
and caches. To reproduce the summary locally,
run `python3 -I tools/edentrace/guest_gaps.py BENCH.json rp4-trace.bin usage.bin`.
Keep the raw traces private.

## Mario Kart link table growth 2026-12-13

In two Grand Prix launches the first game thread spent about **42 ms**
linking a single new block when the number of reference sets reached
262,145. That is more than two frames at 60 fps. The reference sets
track which pieces of translated code jump to each target. A host test
using Eden’s container showed that adding entry 262,145 relocated the
first set. I’m testing a segmented table that keeps existing sets in place.

| np114 race | Display fps | Longest display frame | New blocks in trace | Link time at 262,145 | Guest interval containing that link |
|---|---|---|---|---|---|
| [A](shots/mkgp-np114-jit-a-driving.png) | [58.92](results/bench-mkgp-np114-jit-a-r1-053748.json) | 149.96 ms | 30,114 | [42.49 ms](results/trace/mkgp-np114-jit-a-r1/jit-blocks.json) | [92.58 ms](results/trace/mkgp-np114-jit-a-r1/guest-gaps.json) |
| [B](shots/mkgp-np114-jit-b-driving.png) | [59.35](results/bench-mkgp-np114-jit-b-r1-054455.json) | 49.99 ms | 28,634 | [41.86 ms](results/trace/mkgp-np114-jit-b-r1/jit-blocks.json) | [64.09 ms](results/trace/mkgp-np114-jit-b-r1/guest-gaps.json) |

The 33-second traces include the 30-second display windows. The
[diagnostic patch](eden/experiments/np114.patch) adds a timer for each
Dynarmic cache miss, with markers for the stages of compilation. Both
races used the same 121 settings as np112, 1× handheld output, PanVK 5m
and 9,034 pipelines. Neither trace recorded a full JIT cache clear.

**There are separate causes for the remaining pauses.** During the
longest gap between guest submissions in A, all three game threads
used more than 96% of a core for about 210 ms. None compiled a new
block and GPU activity averaged 4.69%. Other intervals involved many
new blocks. One 90.87 ms gap included 74.73 ms of compilation on the
third game thread. None of these guest intervals maps directly to one
display frame.

To reproduce the [block summary](tools/edentrace/jit_blocks.py), run
`python3 -I tools/edentrace/jit_blocks.py rp4-trace.bin usage.bin`.
Run the [gap analysis](tools/edentrace/guest_gaps.py) separately for
the display window. Both preserve the order of events with equal
timestamps. With duplicate thread names the gap analysis requires a
unique thread that actually compiled code. Only the summaries,
display measurements and gameplay frames are included here.

## A segmented link table in Mario Kart 2026-12-13

Using a [segmented table](eden/experiments/np118.patch) brought the
[42 ms growth event](#mario-kart-link-table-growth-2026-12-13) below
**0.07 ms** in both races. End-to-end performance still fell short.

| With tracing | Display fps | Longest display frame | New blocks in trace | Time to cross 262,144 entries | Guest interval containing that event |
|---|---|---|---|---|---|
| [np116 A](shots/mkgp-np116-jit-a-driving.png) | [58.79](results/bench-mkgp-np116-jit-a-r1-055219.json) | 66.64 ms | 29,913 | [0.0585 ms](results/trace/mkgp-np116-jit-a-r1/jit-blocks.json) | [56.32 ms](results/trace/mkgp-np116-jit-a-r1/guest-gaps.json) |
| [np116 B](shots/mkgp-np116-jit-b-driving.png) | [56.79](results/bench-mkgp-np116-jit-b-r1-060005.json) | 483.18 ms | 25,136 | [0.0689 ms](results/trace/mkgp-np116-jit-b-r1/jit-blocks.json) | [40.70 ms](results/trace/mkgp-np116-jit-b-r1/guest-gaps.json) |

The crossing occurred during relinking in A and linking in B. The
[host test](eden/experiments/test_segmented_refs.py) fills 262,144
entries, checks the first set’s address after one more insertion,
checks all old entries and exercises inserting duplicate values,
clearing and reuse. The original map moved the first
set and the segmented map passed. Only the outer map changed.

The first lap of B had six guest gaps over 100 ms. During the 530.25 ms
gap, all three game threads used over 97% of a core while the GPU
averaged 1.97% busy. Only 0.37 ms was spent compiling new code.
The [np116 diagnostic patch](eden/experiments/np116.patch) also timed
64-bit guest translation. Mario Kart 1.0.0 runs as a 32-bit guest.
Only the common backend markers fired, so the trace cannot separate
instruction decoding from optimization or measure total time executing
translated code. It did measure the combined time to generate the
intermediate representation, 47.60 µs per new block in A and 46.66 µs
in B, including any time off the CPU.

| Without tracing | Driving windows | Combined fps | One refresh | p99 ms | Longest ms | Over 100 ms |
|---|---|---|---|---|---|---|
| [np118](shots/mkgp-np118-refs-a-driving.png) | [58.85](results/bench-mkgp-np118-refs-a-r1-060805.json) / [58.65](results/bench-mkgp-np118-refs-a-r2-060844.json) | **58.75** | 98.10% | 33.32 | 116.63 | 1 |

The untraced run used 1× handheld output, the original PanVK 5m,
9,034 pipelines and the same 121 settings as np112. The kart reached
[the turn](shots/mkgp-np118-refs-a-r1.png) and
[lap two](shots/mkgp-np118-refs-a-end.png). No thermal stop or memory
fault appeared. One race at 58.75 fps gives no evidence of an overall
improvement on the [59.19 fps release average](#grand-prix-on-eden-rp4-np112-2026-12-13).
I kept the release score while testing how much work the 32-bit
decoder can move to build time.

## Mario Kart with precomputed instruction masks 2026-12-13

Two 30-second Grand Prix captures on [np120](eden/experiments/np120.patch)
averaged **60.00 fps** with **one late frame out of 3,601**.
Both used the same 121 settings, the original 5m driver, 9,034
pipelines and 1× handheld output. Neither [A](results/trace/mkgp-np120-mask-a-r1/guest-gaps.json) nor
[B](results/trace/mkgp-np120-mask-b-r1/guest-gaps.json) had a guest
submission gap of 50 ms or longer. These short diagnostic runs are
separate from the release checks.

| Traced build | New blocks | Generate IR per block | Total per block | Display fps | One refresh | Longest display frame |
|---|---|---|---|---|---|---|
| [Original np114](#mario-kart-link-table-growth-2026-12-13) | 58,748 | 47.33 µs | 76.47 µs | 59.14 | 98.93% | 149.96 ms |
| [Segmented table np116](#a-segmented-link-table-in-mario-kart-2026-12-13) | 55,049 | 47.17 µs | 75.21 µs | 57.79 | 98.36% | 483.18 ms |
| [Table and masks np120 A](shots/mkgp-np120-mask-a-driving.png) | [25,173](results/trace/mkgp-np120-mask-a-r1/jit-blocks.json) | 8.36 µs | 36.01 µs | [60.02](results/bench-mkgp-np120-mask-a-r1-061653.json) | 100% | 16.71 ms |
| [Table and masks np120 B](shots/mkgp-np120-mask-b-driving.png) | [28,133](results/trace/mkgp-np120-mask-b-r1/jit-blocks.json) | 8.18 µs | 35.00 µs | [59.99](results/bench-mkgp-np120-mask-b-r1-062413.json) | 99.94% | 33.27 ms |
| np120 combined | 53,306 | **8.27 µs** | **35.48 µs** | **60.00** | **99.97%** | **33.27 ms** |

**What changed.** Mario Kart 1.0.0 uses the 32-bit Dynarmic decoder.
The patterns that identify each instruction are fixed at build time.
Clang was still generating calls to calculate the mask and expected
value from those patterns. Putting the result in a `constexpr` variable
before unpacking it forces that work to happen when building Eden.
Pattern order, handler choice and the generated code path are unchanged.
The other change from np112 is the segmented table.

The release build’s ARM and Thumb translation objects originally had
197 and 503 call sites for `GetMaskAndExpect` according to
`llvm-objdump -drC`. Both have zero with the change. The rollback
reproduced all 700 calls. The [host check](eden/experiments/test_a32_masks.py)
independently computes the mask and expected value for all 788 patterns
in five decoder headers and checks them against the C++ calculation.

**Measurement.** Each row weights block timing by complete blocks during
the 33-second traces. IR is the intermediate representation produced by
translation and optimization. Total time includes IR, machine code
emission, linking and registration. The mean time per block includes
preemption and should not be interpreted as frame latency. The
[analyzer](tools/edentrace/jit_blocks.py) accepts `--bench BENCH.json`
to handle a capture that starts during compilation. B started with
the final nine records of one block 1.75 seconds before measurement.
Only those nine records were excluded. Both display windows are intact.
The [first](shots/mkgp-np120-mask-a-end.png) and
[second](shots/mkgp-np120-mask-b-end.png) launches reached the banked
turn. Neither had a thermal stop or logged fault. The large stalls in
np116 B did not recur in these two runs. The traces cannot establish
that these stalls are gone.

## Mario Kart and Kakariko on Eden RP4 np122 2026-12-13

The [np122 build](eden/experiments/np122.patch) combines the segmented
link table and the [32-bit decoder change](#mario-kart-with-precomputed-instruction-masks-2026-12-13).
All timing probes added for np120 are gone. I verified that applying
the complete tuning patch to the base source reproduces all 74 changed
files used to build the candidate.

### Grand Prix with twelve karts

The first two launches used the same two 30-second driving windows
as [np112](#grand-prix-on-eden-rp4-np112-2026-12-13), including every
late frame. The continuous drive is a separate check with a cooler
start. Settings, driver, 9,034 pipelines, 1× handheld output, Smart
Steering and 50cc were unchanged. Neither build generated frames.

| Launch | Measured fps | Combined fps | One refresh | p99 ms | Longest ms | Over 100 ms |
|---|---|---|---|---|---|---|
| [A](shots/mkgp-np122-mask-a-driving.png) | [60.02](results/bench-mkgp-np122-mask-a-r1-063111.json) / [59.52](results/bench-mkgp-np122-mask-a-r2-063149.json) | 59.77 | 99.58% | 16.68 | 33.37 | 0 |
| [B](shots/mkgp-np122-mask-b-driving.png) | [59.75](results/bench-mkgp-np122-mask-b-r1-063915.json) / [59.85](results/bench-mkgp-np122-mask-b-r2-063951.json) | 59.80 | 99.75% | 16.69 | 99.98 | 0 |
| A and B | 120 seconds | **59.79** | **99.67%** | 16.69 | 99.98 | 0 |
| [Continuous](shots/mkgp-np122-mask-steady-a-driving.png) | [90 seconds](results/bench-mkgp-np122-mask-steady-a-r1-065449.json) | **58.61** | **99.41%** | 16.69 | 633.13 | 6 |

The matched shorter runs improved from 59.19 to 59.79 fps and cut
late frames from 59 to 24. The [turn](shots/mkgp-np122-mask-b-r1.png)
and [second lap](shots/mkgp-np122-mask-a-end.png) show the reflection
fix, road detail, shadows and kart lighting. These views cannot verify
every highlight against original hardware.

**Long drive.** Both builds started this check at a case sensor reading
of 32.98 °C. On np122 the three parts averaged 59.85, 56.75 and
59.22 fps. The longest pause began at 53.95 seconds. Another 366.55 ms
pause followed at 56.65 seconds. Four other frames took 166.62–166.63 ms.
The case peaked at 48.01 °C. The guard stayed active. There were no guest
faults or GPU errors. The [end](shots/mkgp-np122-mask-steady-a-end.png)
shows the kart still racing on lap two. The np112 continuous check had
averaged 59.56 fps with a 66.66 ms maximum.

Pooling all five windows on each build gives 210 seconds of driving
per build. Late frames fell from 95 to 55, but lost refreshes rose from
141 to 155. Average fps fell from 59.35 to 59.28. Those long pauses
outweighed the improvements elsewhere. More evidence is needed before
replacing the release.

### BotW on Kakariko’s main road

BotW 1.9.0 used NCE, the original 6g driver, 6,044 pipelines and all
121 reference settings. The 20-second walk at 1× handheld output
[averaged 27.61 fps](results/bench-botw-np122-shops-verify-a-r1-070100.json)
with 80.83% on time, 50.00 ms p99, 66.64 ms maximum and 92.7% GPU
activity. The game can vary its internal resolution. Camera offsets
were 2.5% at the [start](shots/botw-np122-shops-verify-a-r1-pre.png)
and 1.5% at the [end](shots/botw-np122-shops-verify-a-r1-end.png).
That is close to the [np112 check](#kakariko-check-on-eden-rp4-np112-2026-12-13)
of 27.64 fps. The [complete nightly pair](#nightly-comparison-and-release-decision-2026-12-13)
averaged 24.84 fps here. The 32-bit decoder work does not apply to
NCE. After the four launches I verified the 170 saved files including
profiles, game saves and caches.

## Mario Kart game thread timing over 90 seconds 2026-12-13

I ran four continuous 90-second drives with diagnostics enabled to
investigate the [633 ms pause](#mario-kart-and-kakariko-on-eden-rp4-np122-2026-12-13).
The longest displayed frame in these four runs lasted 83.31 ms. **The
large freeze did not recur, and its cause remains open.** Timing probes
can change scheduling. These runs are excluded from the release scores.

| Diagnostic race | Display fps | One refresh | Max display ms | Guest gaps ≥50 ms | Scheduler callbacks in 93 seconds |
|---|---|---|---|---|---|
| [np124 A](shots/mkgp-np124-jit-steady-a-driving.png) | [59.68](results/bench-mkgp-np124-jit-steady-a-r1-071551.json) | 99.42% | 33.35 | [3](results/trace/mkgp-np124-jit-steady-a-r1/guest-gaps.json) | [9,300](results/trace/mkgp-np124-jit-steady-a-r1/execution.json) |
| [np124 B](shots/mkgp-np124-jit-steady-b-driving.png) | [59.69](results/bench-mkgp-np124-jit-steady-b-r1-073005.json) | 99.50% | 83.31 | [2](results/trace/mkgp-np124-jit-steady-b-r1/guest-gaps.json) | [9,300](results/trace/mkgp-np124-jit-steady-b-r1/execution.json) |
| [np128 A](shots/mkgp-np128-sync-steady-a-driving.png) | [59.66](results/bench-mkgp-np128-sync-steady-a-r1-074346.json) | 99.40% | 33.36 | [1](results/trace/mkgp-np128-sync-steady-a-r1/guest-gaps.json) | [9,300](results/trace/mkgp-np128-sync-steady-a-r1/execution.json) |
| [np128 B](shots/mkgp-np128-sync-steady-b-driving.png) | [59.71](results/bench-mkgp-np128-sync-steady-b-r1-075807.json) | 99.48% | 33.34 | [0](results/trace/mkgp-np128-sync-steady-b-r1/guest-gaps.json) | [9,300](results/trace/mkgp-np128-sync-steady-b-r1/execution.json) |

**What the scheduler saw.** [np124](eden/experiments/np124.patch) timed
the 32-bit game threads and recorded each scheduler preemption callback.
The longest gap between guest submissions lasted 139.05 ms, beginning
40.17 seconds into B. The scheduler callback ran 14 times. The first
and third game threads each spent about 126 ms inside a single call to
Dynarmic. The second thread’s longest such call was 5.37 ms. All three
used at least 96% of a core, with no new compilation and only 8.81% GPU
activity. The other four gaps showed a similar split. Calls can include
guest work, waiting inside the emulator and time off the CPU. A
preemption callback does not guarantee a switch of guest threads.

**Shared memory.** [np128](eden/experiments/np128.patch) added samples
of the global exclusive monitor lock, counts of exclusive operations,
guest timer reads and groups of system calls. The only gap over 50 ms
included 36.39 ms of new compilation on the third thread. These
measurements do not establish that the global lock caused the long
pauses. I left synchronization unchanged.

All four races used the original 5m driver, 9,034 pipelines, 1× handheld
output and the same 121 settings. Each reached the second lap. No
thermal stop or memory fault appeared. The original traces, settings,
shader caches and saves were restored after each launch. To reproduce
the [summary](tools/edentrace/execution.py), run
`python3 -I tools/edentrace/execution.py BENCH.json rp4-trace.bin usage.bin`.
Only the aggregated counts and timings are included alongside the
[guest gap measurements](tools/edentrace/guest_gaps.py).

## Grand Prix on Eden RP4 np130 2026-12-13

**Decision.** I kept the 32-bit decoder and segmented link table in
Eden RP4 np130 with the original PanVK drivers. Across five minutes
of Grand Prix driving per build, the new code delivered 113 more frames
and reduced late frames from 184 to 70. It still falls short of 60 fps.
Both builds produced six pauses over 100 ms. The worst pause increased
from 450 to 633 ms. The cause of those long pauses remains unresolved.

**How the comparison changed.** The [initial comparison](#mario-kart-and-kakariko-on-eden-rp4-np122-2026-12-13)
had only one continuous drive per build and favored the original by
0.07 fps overall. I repeated that drive on each build, with the same
start temperature limit. The original also had a long pause on the repeat.
Android received higher version codes for the two installs. I verified
that the packaged native libraries for np129 and np130 matched np112
and np122 respectively. The [cumulative release patch](eden/rp4-tuning.diff)
includes the [np122 changes](eden/experiments/np122.patch).

| Continuous drive | fps | One refresh | p99 ms | Longest ms | Frames over 100 ms |
|---|---|---|---|---|---|
| [Original A](shots/mkgp-np112-idle8-steady-a-end.png) | [59.56](results/bench-mkgp-np112-idle8-steady-a-r1-050913.json) | 99.33% | 16.69 | 66.66 | 0 |
| [Original B](shots/mkgp-np129-idle8-steady-b-end.png) | [58.44](results/bench-mkgp-np129-idle8-steady-b-r1-081126.json) | 98.31% | 33.32 | 449.86 | 4 |
| [Revised A](shots/mkgp-np122-mask-steady-a-end.png) | [58.61](results/bench-mkgp-np122-mask-steady-a-r1-065449.json) | 99.41% | 16.69 | 633.13 | 6 |
| [Revised B](shots/mkgp-np130-mask-steady-b-end.png) | [59.85](results/bench-mkgp-np130-mask-steady-b-r1-082503.json) | 99.72% | 16.69 | 33.34 | 0 |

Every group includes all of its SurfaceFlinger intervals. The shorter
comparison is [two original launches](#grand-prix-on-eden-rp4-np112-2026-12-13)
and [two revised launches](#mario-kart-and-kakariko-on-eden-rp4-np122-2026-12-13)
with two 30-second windows in each. The other two launches per build
ran for 90 seconds apiece without a screenshot break. The five-minute
figures pool all six windows per build by elapsed time. The tests covered
Mario Kart Stadium in 50cc Grand Prix, with 12 karts, Smart Steering,
1× handheld output and no generated frames. They reached lap two.
A complete race or cup could expose other problems.

| Driving time per build | Original fps | Revised fps | Original on time | Revised on time | Late frames, original → revised |
|---|---|---|---|---|---|
| 120 s across shorter windows | 59.19 | 59.79 | 99.17% | 99.67% | 59 → 24 |
| 180 s across continuous drives | 59.00 | 59.23 | 98.82% | 99.57% | 125 → 46 |
| **300 s combined** | **59.08** | **59.45** | **98.96%** | **99.61%** | **184 → 70** |

The 99th percentile improved from 33.31 to 16.69 ms. Total lost
refreshes fell from 283 to 170. The two 90-second repeats started
with case readings of 32.98 and 32.93 °C. The CPU peaked at 86.07 °C and
84.86 °C in the guard samples. Both loads used the original PanVK 5m
and 9,034 pipelines. The 121 settings matched across all eight launches.
The repeats showed no thermal stop, guest memory error or GPU fault.
The [opening straight](shots/mkgp-np130-mask-steady-b-driving.png) and
[banked turn](shots/mkgp-np130-mask-steady-b-end.png) retained shading,
track detail and reflections. The [earlier diagnostic races](#mario-kart-with-precomputed-instruction-masks-2026-12-13)
and [scheduler probes](#mario-kart-game-thread-timing-over-90-seconds-2026-12-13)
are excluded from this comparison.

## Kakariko on Eden RP4 np130 2026-12-13

I repeated the same 20-second walk on the installed APK. The
[start](shots/botw-np130-shops-verify-b-r1-pre.png) and
[end](shots/botw-np130-shops-verify-b-r1-end.png) passed the HUD and
camera checks. The scenery offsets from the reference were −2.75%
and −2.25% of screen width. Both runs used BotW 1.9.0, NCE, 1× handheld
output, PanVK 6g and 6,044 saved pipelines. All 121 compared settings
matched the reference. BotW can lower its internal resolution.

| Main road | fps | Two refreshes | p99 ms | Longest ms | GPU busy |
|---|---|---|---|---|---|
| [np122](results/bench-botw-np122-shops-verify-a-r1-070100.json) | 27.61 | 80.83% | 50.00 | 66.64 | 92.7% |
| [np130](results/bench-botw-np130-shops-verify-b-r1-083113.json) | 27.16 | 76.65% | 50.00 | 83.31 | 93.1% |
| Same native code, combined | **27.39** | **78.76%** | 50.00 | 83.31 | 92.9% |

This is close to the [four-walk reference](#kakariko-frame-waits-2026-12-12)
of 27.47 fps. I kept that reference in the table. The Mario Kart
decoder change applies to 32-bit guests. BotW uses native execution.
The [Eden and Mesa nightly comparison](#nightly-comparison-and-release-decision-2026-12-13)
averaged 24.84 fps with both updates on this road. The device retains
the tuned release with the original drivers. The nightly source and
patches remain separate.

After testing, I verified the installed APK against the np130 build
and checked all 170 original profile, shader cache and save files.
Both emulators were stopped, the tracing properties were clear and
the device was asleep. No heat guard trip or guest fault occurred
during the last walk. There are still 30 games meeting target out of 36.

## Kakariko vertex shader tests on np130 2026-12-13

I tested [four PanVK builds](panvk/README.md#kakariko-vertex-shader-tests-on-np130)
with BotW 1.9.0 on Eden RP4 np130. The 121 emulator settings in the logs
matched across launches, including NCE, 1× handheld output and the 30 fps
target. The game's own [dynamic internal resolution](#kakariko-render-resolution)
remained enabled. Each walk used the [same inputs](harness/bench_botw_plateau.sh)
for 20 seconds in front of the shops. I used a fresh copy of the early
story save for each launch. The GPU clock samples were 836 MHz throughout
the timed walks.

### First launch of each build

Each launch began with the original Vulkan files and 6,044 pipeline
entries. The release could use its existing cache. The experiments
rebuilt pipelines for the new driver. Load times below run from Eden's
pipeline count to the cache write. CPU peaks are from the thermal guard
over the whole launch.

| Driver | Load s | Start case °C | Peak CPU °C | fps | On time | p99 ms | Worst ms | GPU busy | Million words/s |
|---|---|---|---|---|---|---|---|---|---|
| [Release](shots/botw-np130-shops-constants-a-r1-pre.png) | 1.91 | 34.34 | 82.95 | [27.54](results/bench-botw-np130-shops-constants-a-r1-083901.json) | 80.07% | 50.00 | 66.65 | 90.7% | 0.814 |
| [Reuse](shots/botw-np130-shops-idvs-reuse-b-r1-pre.png) | 6.59 | 35.58 | 86.53 | [28.06](results/bench-botw-np130-shops-idvs-reuse-b-r1-084420.json) | 80.25% | 49.99 | 66.65 | 86.5% | 7.064 |
| [Group](shots/botw-np130-shops-idvs-group-c-r1-pre.png) | 6.78 | 35.52 | 86.96 | [28.29](results/bench-botw-np130-shops-idvs-group-c-r1-085031.json) | 83.92% | 50.00 | 83.16 | 86.2% | 7.139 |
| [Distinct](shots/botw-np130-shops-idvs-distinct-d-r1-pre.png) | 6.57 | 35.46 | 86.25 | [28.21](results/bench-botw-np130-shops-idvs-distinct-d-r1-085640.json) | 79.47% | 50.00 | 66.63 | 85.2% | 7.856 |
| [First buffer](shots/botw-np130-shops-idvs-first-g-r1-pre.png) | 7.07 | 35.69 | 88.99 | [28.41](results/bench-botw-np130-shops-idvs-first-g-r1-091634.json) | 84.53% | 50.01 | 83.31 | 91.0% | 4.796 |

The last column uses the change in the driver's resolved 32-bit word
counter between the first and last five-second log samples around each
walk. It includes both shader stages. First buffer cut that rate by
33% versus Group and by 39% versus Distinct. The [scenery check](harness/botw_kakariko_view.py)
put Reuse up to 7.75% of screen width away from the release camera.
After I tightened the last camera turn, the other experiments were
within 4.75% of the release. Different views, starting temperatures and
cache work limit what one walk can show.

### Relaunch with a matching driver cache

I copied each build's saved pipeline cache into the temporary test
before launch. The game still loaded 6,044 pipelines. I pooled the
display intervals from two consecutive walks per launch. A frame is
on time when it lasts two display refreshes.

| Driver | Load s | Start case °C | Peak CPU °C | Walks in fps | Pooled fps | On time | p99 ms | Worst ms | ≥4 refreshes | GPU busy |
|---|---|---|---|---|---|---|---|---|---|---|
| [Release](shots/botw-np130-shops-constants-warm-e-r2-end.png) | 1.97 | 35.58 | 88.07 | [27.51](results/bench-botw-np130-shops-constants-warm-e-r1-090237.json) / [27.69](results/bench-botw-np130-shops-constants-warm-e-r2-090300.json) | **27.60** | 81.18% | 50.01 | 66.65 | 5 | 93.2% |
| [Group](shots/botw-np130-shops-idvs-group-warm-f-r2-end.png) | 1.93 | 35.69 | 88.53 | [27.84](results/bench-botw-np130-shops-idvs-group-warm-f-r1-090927.json) / [27.56](results/bench-botw-np130-shops-idvs-group-warm-f-r2-090951.json) | **27.70** | 77.19% | 50.00 | 50.16 | 0 | 85.9% |

Group was within 1.88% of the release camera at all four checkpoints.
It avoided four-refresh frames but had 34 early and 219 late intervals
in 1,109 frames. The release had 10 early and 198 late in 1,105 frames.
Mean absolute error rose from 3.219 to 3.806 ms. The initial advantage
in frame pacing disappeared on relaunch.

First buffer loaded the cache in 1.86 seconds. The [first walk](results/bench-botw-np130-shops-idvs-first-warm-h-r1-092305.json)
reached 28.36 fps with 83.98% on time. During the second walk the CPU
sensor reported 90.91 °C and thermal status 4. The guard paused the game.
I excluded the incomplete window and left this launch out of the paired
table. The CPU returned to status 0 on the next sample. The Retroid used
High Performance and the Sport fan setting throughout.

**Decision.** Keep the original 6g AFBC h16 driver for BotW. The short
tests improved average speed, but none established a steady 30 fps with
repeatable frame pacing and acceptable temperatures.

### Checks

I rebuilt the original driver and all four variants from the patches
and compared each binary byte for byte. The [component tests](panvk/experiments/test_idvs_reuse.py)
cover permuted and overlapping vector loads, partial vectors, reserved
words and capacity limits. The [grouping test](panvk/experiments/test_group.py)
compares a per-word reference against the grouped copy loop on 25,000
generated layouts. Both passed with address and undefined behavior
sanitizers.

The completed walks passed the HUD checks. The tree, shops, shadows,
fire and characters were visible in the checkpoints. There were no
logged guest faults, unresolved words or failed GPU jobs. I restored
the original driver selection, save and both Vulkan caches after each
launch. All 170 tracked files matched the pre-test hashes.

## Mario Kart display stalls on np130 2026-12-13

The intermittent freeze returned on the unmodified np130 release. In a
[90-second race](results/bench-mkgp-np130-stall-a-r1-094639.json) eight pauses over 100 ms cost 118 of
140 missed refreshes. During the longest one, **583.13 ms**, each of
the three game threads used over 96% of a CPU core. The GPU was busy
1.75% of the time. The data point to CPU work or waiting on the game
threads. They do not identify the code responsible.

| Start (s) | Display (ms) | Game 0 (%) | Game 1 (%) | Game 2 (%) | GPU (%) |
|---|---|---|---|---|---|
| 2.832 | 183.28 | 95.76 | 93.58 | 94.70 | 5.11 |
| 3.299 | 216.60 | 94.24 | 94.21 | 90.66 | 7.70 |
| 13.446 | 283.25 | 95.41 | 95.14 | 93.81 | 3.99 |
| 18.811 | 149.95 | 98.06 | 98.95 | 98.56 | 0.61 |
| 20.443 | 283.25 | 94.79 | 97.37 | 96.14 | 4.06 |
| 49.301 | 149.96 | 94.91 | 91.88 | 89.48 | 10.23 |
| 58.631 | 249.92 | 97.25 | 95.25 | 94.55 | 4.08 |
| 87.905 | 583.13 | 98.40 | 97.75 | 96.48 | 1.75 |

### Measurement

- The [opening](shots/mkgp-np130-stall-a-driving.png) and [second lap](shots/mkgp-np130-stall-a-end.png)
  show Mario Kart Stadium in 50cc Grand Prix with Smart Steering, 12 karts
  and 1× handheld output. All 121 settings matched the previous np130 run,
  including the original game timing and no generated frames. PanVK 5m
  loaded 9,034 pipelines. The CPU and case readings peaked at 84.49 and
  48.91 °C in the thermal guard. A separate GPU wait warning occurred
  68.6 seconds before the measured window.
- The average was 58.46 fps, 25 late frames in 5,262 and 16.69 ms p99.
  The [five-minute score](#grand-prix-on-eden-rp4-np130-2026-12-13)
  excludes this diagnostic. Sampling adds work even with Eden tracing off.
- The [summary](results/trace/mkgp-np130-stall-a-r1/display-activity.json)
  uses all the measured display timestamps. Whole counter samples within
  each interval give thread utilization and GPU busy time. The counters
  averaged 54.28% GPU activity over the race at 836 MHz. The sampling
  period was 5 ms and the longest step was 12.42 ms. A display interval
  can lag the game work that produced it.

Run [the analyzer](tools/gtl/display_activity.py) with
`python3 -I tools/gtl/display_activity.py BENCH.json DISPLAY.txt USAGE.bin`.
Use the overlapping `RP4_SF_CAPTURE` from [bench.py](harness/bench.py)
and a simultaneous [GTL](tools/gtl/gtl.c) capture. It checks the raw
timestamps against every benchmark interval before reporting activity.
Keep both raw captures private.

## Mario Kart with direct ARM64 locking 2026-12-13

**Rejected.** The [np132 experiment](eden/experiments/np132.patch)
made an isolated lock and update faster. Mario Kart still froze
repeatedly between the [opening straight](shots/mkgp-np132-direct-b-driving.png)
and [lap two](shots/mkgp-np132-direct-b-end.png). I restored the release code in np133.
The native library is byte-identical to np130.

### Why try it

Earlier [CPU probes](#mario-kart-game-thread-timing-over-90-seconds-2026-12-13)
reported a count every 2,048 calls to the shared exclusive monitor.
They imply about 785,000 and 797,000 acquisitions per second in the
two 90-second np128 windows. The monitor coordinates exclusive reads
and writes across emulated cores. The Android ARM64 patch executes the
lock directly, bypassing a one-time setup check and indirect call.
An uncontended acquisition skips the initial event instructions.
A contended load still arms the hardware monitor before waiting.
The patch keeps the shared lock, reservation checks and release ordering.

### Isolated test on the Retroid

The [standalone test](eden/experiments/lock_bench.cpp) compares both
implementations in one process on the large CPU cores. Each worker
increments a shared counter under the lock. The time per update is
wall time divided by the total number of increments. For three workers
this measures throughput across the threads. It does not measure the
waiting time of a particular worker.

| CPU cores | Updates per run | Original ns per update | Direct ns per update | Medians |
|---|---|---|---|---|
| 1 | 500,000 | 23.393, 23.566, 23.439, 23.238 | 11.784, 11.826, 11.840, 11.816 | 23.42 → 11.82 |
| 3 | 300,000 | 96.268, 95.822, 95.501, 93.641 | 55.173, 53.685, 55.133, 55.341 | 95.66 → 55.15 |

The test alternated the order in pairs and verified each counter.
I excluded the first attempt with the display asleep because CPU
placement failed. The complete run used an awake device. The separate
[host test](eden/experiments/test_np132.py) exercised the real exclusive
monitor with four threads and 200,000 successful updates. It also checked
mutual invalidation, separate addresses and failed writes.

### Grand Prix

The [90-second drive](results/bench-mkgp-np132-direct-b-r1-100554.json) averaged **54.90 fps**.
Six stalls over 100 ms cost 436 of 461 missed refreshes, despite
16.69 ms p99. The [longest pause](results/trace/mkgp-np132-direct-b-r1/display-activity.json)
lasted 2,215.95 ms. The three game threads used 99.69%, 98.87% and
99.06% of a CPU core and the GPU was 0.90% busy. A separate pause
at 45.09 s included a 111 ms gap between activity samples. The largest
sample step in the longest pause was 5.5 ms. SurfaceFlinger timestamps
covered the whole race.

All 121 settings matched the [earlier control](#mario-kart-display-stalls-on-np130-2026-12-13).
The game used 1× handheld output, PanVK 5m, 9,034 cached pipelines,
50cc Grand Prix and Smart Steering. The case started at 33.72 °C
versus 32.98 °C for that earlier run. The guard saw peaks of 87.02 °C
CPU and 49.33 °C case. The game reached lap two without a thermal stop.
The races had different traffic. A single drive cannot establish the
size of a regression or the cause of the stalls.

## Mario Kart release repeat after direct locking 2026-12-13

The [release repeat](results/bench-mkgp-np133-control-b-r1-102317.json) delivered 402 more frames over 90 seconds
compared with [direct ARM64 locking](#mario-kart-with-direct-arm64-locking-2026-12-13).
The release missed more individual frame deadlines, but the stalls were
shorter and cost far fewer refreshes overall.

| Build | Start case °C | FPS | Late frames | Missed refreshes | Over 100 ms | Longest ms |
|---|---|---|---|---|---|---|
| np132 direct lock | 33.72 | 54.90 | 31 | 461 | 6 | 2,215.95 |
| np133 original lock | 33.86 | 59.36 | 36 | 59 | 2 | 233.26 |

I ran the same external CPU and GPU sampler in both races. All 121 settings
matched and the starting Vulkan caches were identical. The game used
1× handheld output, the 5m driver and 9,034 pipelines. The
[start](shots/mkgp-np133-control-b-driving.png) and [lap two](shots/mkgp-np133-control-b-end.png)
show the track, shadows and kart lighting. The nearby racers varied.
The guard recorded peaks of 88.09 °C CPU and 49.62 °C case.
Both races completed with no guard stop or reported GPU fault.

The [233 ms interval](results/trace/mkgp-np133-control-b-r1/display-activity.json)
had 96.85%, 92.97% and 8.20% game thread activity with 6.68% GPU
activity. During the other long pause, 133 ms, all three threads used
at least 89% of a core. These samples show when a thread was running.
They cannot distinguish a busy wait from useful work. The two release
diagnostics together averaged 58.91 fps. They remain separate from
the [score without sampling](#grand-prix-on-eden-rp4-np130-2026-12-13).

## Sampling Mario Kart stalls on np134 2026-12-13

During eight gaps over 50 ms between game submissions, **883 of 970
samples on the second game thread were in the shared lock routine**.
Of these, 866 were at the load or test of the lock word. This is
consistent with a thread struggling to acquire the lock. Samples alone
cannot distinguish a single long wait from many short attempts.

| Start (s) | Guest gap (ms) | Samples per thread | Thread 0 lock | Thread 1 lock | Thread 1 load or test | Thread 2 lock |
|---|---|---|---|---|---|---|
| 4.907 | 294.23 | 117 | 81 | 82 | 80 | 0 |
| 39.424 | 153.97 | 48 | 32 | 32 | 32 | 0 |
| 40.658 | 333.69 | 134 | 0 | 124 | 120 | 53 |
| 49.758 | 677.42 | 303 | 0 | 291 | 289 | 132 |
| 51.791 | 82.77 | 13 | 0 | 13 | 13 | 5 |
| 78.215 | 211.37 | 75 | 0 | 75 | 73 | 22 |
| 80.202 | 375.53 | 155 | 1 | 149 | 146 | 60 |
| 87.391 | 309.90 | 125 | 1 | 117 | 113 | 50 |

### The longest freeze

The [633.13 ms display interval](results/trace/mkgp-np134-sample-a-r1/display-activity.json)
began 49.834 seconds into the drive. A 677.42 ms gap between guest
submissions began at 49.758 seconds. These measurements overlap but
describe different parts of the pipeline. During the guest gap the
three threads used 99.35%, 99.39% and 99.09% of a CPU core. The GPU
was 1.58% busy.

- The first game thread was running translated code in 300 of 303
  samples. One instruction accounted for 128 of them.
- The second was in the monitor lock routine in 291 samples, including
  289 on its load or test.
- The third had 132 samples in the lock routine, 118 near emulator code
  and 47 in translated code. The native samples across all eight gaps
  included memory reads. The signal can arrive after the sampled
  instruction, and the count does not measure successful acquisitions.

### Reproduction and limits

[The diagnostic patch](eden/experiments/np134.patch) applies to np130,
including its [trace source](eden/rp4_trace.cpp). It keeps the original
lock. I used the standard three game thread priorities from the saved
Mario Kart profile. When tracing, a poller checks for a guest frame
every 8 ms. After a gap reaches 48 ms it requests a sample from each
game thread approximately every 2 ms until submissions resume.
A sample classifies the interrupted instruction. The lock counts
include the short generated acquisition, return and release code.
The [analysis](tools/edentrace/stall_samples.py) counts samples from
48 ms into each qualifying gap up to the next submission. The
[summary](results/trace/mkgp-np134-sample-a-r1/stall-samples.json) contains
no addresses. Keep all raw traces private.

The [90-second drive](results/bench-mkgp-np134-sample-a-r1-104052.json) averaged 58.33 fps. Both this
launch and the [release repeat](#mario-kart-release-repeat-after-direct-locking-2026-12-13)
began at 33.86 °C case temperature. The 121 logged settings, 9,034
cached pipelines, PanVK 5m driver and 1× handheld output matched.
The guard saw 88.18 °C CPU and 49.48 °C case. The
[start](shots/mkgp-np134-sample-a-driving.png) shows the opening straight.
Ink obscures part of the [second lap](shots/mkgp-np134-sample-a-end.png).
One counter step reached 89.60 ms during a different display stall,
at 78.24 seconds. Signal delivery and tracing can affect the result.
This drive is excluded from the release score. I verified that np135
restores the original np130 native library.

## Mario Kart with queued locking on np136 2026-12-13

The [first 90 seconds of Grand Prix](results/bench-mkgp-np136-ticket-a-r1-105718.json) averaged **59.66 fps**.
The longest frame took 49.985 ms. The two races with the original lock
had ten pauses over 100 ms between them. This is promising for the
longest stalls. The rate of late frames barely changed, at 31 in
90 seconds versus 61 in 180 seconds. A release run without profiling
has also gone 90 seconds without a long pause.

| Build | Start case °C | Frames | FPS | Late | Missed refreshes | Over 100 ms | Longest ms |
|---|---|---|---|---|---|---|---|
| [np130](#mario-kart-display-stalls-on-np130-2026-12-13) | 32.98 | 5,262 | 58.46 | 25 | 140 | 8 | 583.13 |
| [np133](#mario-kart-release-repeat-after-direct-locking-2026-12-13) | 33.86 | 5,343 | 59.36 | 36 | 59 | 2 | 233.26 |
| [np136](results/trace/mkgp-np136-ticket-a-r1/display-activity.json) | 33.86 | 5,370 | 59.66 | 31 | 32 | 0 | 49.99 |

All three drives used the external CPU and GPU sampler without
instrumenting Eden. The longest frame in np136 coincided with a
42.20 ms gap in counter samples. SurfaceFlinger recorded the full
interval, but the activity samples cover only 5 ms of it. They cannot
explain this frame. The 121 logged settings, initial shader files,
9,034 cached pipelines, 1× handheld output and PanVK 5m matched.
The [start](shots/mkgp-np136-ticket-a-driving.png) and [lap two](shots/mkgp-np136-ticket-a-end.png)
show the kart and lighting in Mario Kart Stadium. The game ran a
50cc race with 12 karts and Smart Steering. The temperature guard
sampled peaks of 89.16 °C CPU and 50.12 °C case, close to its limits.
I restored and checked the original saves, caches and settings.
This diagnostic is separate from the [release score](#grand-prix-on-eden-rp4-np130-2026-12-13).

### What changed in the emulator

Following the [delayed frame samples](#sampling-mario-kart-stalls-on-np134-2026-12-13),
I changed the order in which game cores can enter Dynarmic’s exclusive
monitor. The [ARM64 Android patch](eden/experiments/np136.patch)
assigns each request a ticket. A core that releases the lock and
immediately asks for it again must wait for earlier tickets. The
guest reservation rules are unchanged. A descheduled ticket holder
can still hold up other cores. No driver or game setting changed.

The [host test](eden/experiments/test_np136.py) checked the order of
three waiters across 32-bit counter wraparound, invalidation when
threads access the same address, independent reservations for separate
addresses and clearing reservations. Four threads completed 200,000
updates using Dynarmic’s monitor. These checks cover the locking
protocol. Other games still need their own performance checks.

## Cross-game checks on six PanVK builds 2026-12-13

These **45 archived captures** come from the December 7–8
[driver sweep](harness/sweep.sh). The harness sent the same sequence
of buttons for a given title and aimed for a 20-second window. The
recorded windows ran for 20.8 to 22.1 seconds. Each number links to the
original fps measurement. Each view shows the frame after that window.
The builds include multiple changes. This table checks for regressions
and cannot attribute a speedup to one patch.

| Game | 5a | 5d | 5g | 5h | 5k | 5m |
|---|---|---|---|---|---|---|
| ANIMAL WELL | [59.82](results/bench-sw-5a-aw-201726.json) [view](shots/sw-5a-aw-end.png) | [59.86](results/bench-sw-5d-aw-212940.json) [view](shots/sw-5d-aw-end.png) | [59.96](results/bench-sw-5g-aw-223424.json) [view](shots/sw-5g-aw-end.png) | [59.96](results/bench-sw-5h-aw-231711.json) [view](shots/sw-5h-aw-end.png) | [59.81](results/bench-sw-5k-aw-042137.json) [view](shots/sw-5k-aw-end.png) | [59.86](results/bench-sw-5m-aw-052155.json) [view](shots/sw-5m-aw-end.png) |
| Celeste | [59.86](results/bench-sw-5a-celeste-201942.json) [view](shots/sw-5a-celeste-end.png) | [59.91](results/bench-sw-5d-celeste-213156.json) [view](shots/sw-5d-celeste-end.png) | [59.91](results/bench-sw-5g-celeste-223639.json) [view](shots/sw-5g-celeste-end.png) | [59.96](results/bench-sw-5h-celeste-231926.json) [view](shots/sw-5h-celeste-end.png) | [59.86](results/bench-sw-5k-celeste-042352.json) [view](shots/sw-5k-celeste-end.png) | [59.96](results/bench-sw-5m-celeste-052410.json) [view](shots/sw-5m-celeste-end.png) |
| FINAL FANTASY IV | [59.96](results/bench-sw-5a-ff4-202141.json) [view](shots/sw-5a-ff4-end.png) | [59.96](results/bench-sw-5d-ff4-213355.json) [view](shots/sw-5d-ff4-end.png) | [59.96](results/bench-sw-5g-ff4-223838.json) [view](shots/sw-5g-ff4-end.png) | [59.96](results/bench-sw-5h-ff4-232124.json) [view](shots/sw-5h-ff4-end.png) | [59.77](results/bench-sw-5k-ff4-042550.json) [view](shots/sw-5k-ff4-end.png) | [59.82](results/bench-sw-5m-ff4-052607.json) [view](shots/sw-5m-ff4-end.png) |
| FINAL FANTASY VI | [57.17](results/bench-sw-5a-ff6-202339.json) [view](shots/sw-5a-ff6-end.png) | [55.79](results/bench-sw-5d-ff6-213553.json) [view](shots/sw-5d-ff6-end.png) | [56.57](results/bench-sw-5g-ff6-224035.json) [view](shots/sw-5g-ff6-end.png) | [56.52](results/bench-sw-5h-ff6-232321.json) [view](shots/sw-5h-ff6-end.png) | [54.78](results/bench-sw-5k-ff6-042748.json) [view](shots/sw-5k-ff6-end.png) | [55.84](results/bench-sw-5m-ff6-052805.json) [view](shots/sw-5m-ff6-end.png) |
| Sea of Stars | [59.77](results/bench-sw-5a-sos-202546.json) [view](shots/sw-5a-sos-end.png) | [59.86](results/bench-sw-5d-sos-213800.json) [view](shots/sw-5d-sos-end.png) | [59.96](results/bench-sw-5g-sos-224242.json) [view](shots/sw-5g-sos-end.png) | [59.77](results/bench-sw-5h-sos-232528.json) [view](shots/sw-5h-sos-end.png) | [59.67](results/bench-sw-5k-sos-042954.json) [view](shots/sw-5k-sos-end.png) | [59.81](results/bench-sw-5m-sos-053011.json) [view](shots/sw-5m-sos-end.png) |
| Stardew Valley | [59.63](results/bench-sw-5a-stardew-202744.json) [view](shots/sw-5a-stardew-end.png) | [59.21](results/bench-sw-5d-stardew-213958.json) [view](shots/sw-5d-stardew-end.png) | [59.63](results/bench-sw-5g-stardew-224439.json) [view](shots/sw-5g-stardew-end.png) | [59.63](results/bench-sw-5h-stardew-232726.json) [view](shots/sw-5h-stardew-end.png) | [59.53](results/bench-sw-5k-stardew-043152.json) [view](shots/sw-5k-stardew-end.png) | [59.54](results/bench-sw-5m-stardew-053209.json) [view](shots/sw-5m-stardew-end.png) |
| The Alto Collection | [59.96](results/bench-sw-5a-alto-202934.json) [view](shots/sw-5a-alto-end.png) | [59.96](results/bench-sw-5d-alto-214148.json) [view](shots/sw-5d-alto-end.png) | [59.96](results/bench-sw-5g-alto-224629.json) [view](shots/sw-5g-alto-end.png) | [59.96](results/bench-sw-5h-alto-232916.json) [view](shots/sw-5h-alto-end.png) | [59.81](results/bench-sw-5k-alto-043341.json) [view](shots/sw-5k-alto-end.png) | [59.96](results/bench-sw-5m-alto-053359.json) [view](shots/sw-5m-alto-end.png) |

- **Final Fantasy VI** includes a scene load. The 5d repeats were
  [56.48](results/bench-sw-5d-re-ff6-215629.json) [view](shots/sw-5d-re-ff6-end.png) and [57.08](results/bench-sw-5d-re2-ff6-220034.json) [view](shots/sw-5d-re2-ff6-end.png). A single 517 ms frame pulled down
  the first 5d run. The [separate steady run](results/bench-ff6-5a-203738.json)
  measured 59.96 fps.
- **Sea of Stars** ends at the title screen on all six builds. Use
  [the prologue run](results/bench-sos-5a-intro-203231.json) for the
  5a opening. **Stardew Valley** ends in the farmhouse, sometimes
  at a sleep prompt. Its additional 5d run was [59.54](results/bench-sw-5d-re-stardew-215826.json) [view](shots/sw-5d-re-stardew-end.png).
- **ANIMAL WELL** and **Celeste** end in their opening areas,
  **Final Fantasy IV** in airship dialogue and **The Alto Collection**
  at the early tutorial. These checks leave later areas unverified.

The [upload change](#in-driver-cpu-profiler-and-builds-4z--5a-2026-12-07)
first appears here in 5a. The [submission and query changes](#super-mario-bros-wonder-on-panvk-builds-5b--5d-2026-12-07)
are covered by 5d, 5g and 5h. The [register change](#animal-crossing-new-horizons--register-spilling-driver-5k-2026-12-08)
and [shuffle change](#blanc--native-subgroup-shuffle-driver-5m-2026-12-08)
have separate performance tests in Animal Crossing and BLANC.
This review changes no scores, profiles or installed drivers.

### Stock driver comparisons

**Little Kitty, Big City** ran at [29.93](results/bench-lkbc-4p-play-060042.json) fps at
the original speed limit. At the experimental 200% limit the
[PanVK test](shots/lkbc-sl200-play-end.png) measured
[31.12](results/bench-lkbc-sl200-4x-play-190550.json) fps and
[Arm with stockpin](shots/lkbc-pgs-end.png) measured
[35.24](results/bench-lkbc-pg200-stock-play-191125.json) fps. This compares two complete
driver paths. It does not isolate the effect of CPU placement.
The saved 100% limit preserves the 30 fps cap. The faster test had
uneven pacing and unverified game speed.

The [Tinykin and Pokémon comparisons](#speed-limit-200--for-30-capped-unity-games-2026-12-07)
also use the experimental limit. Tinykin reached 59.80 fps on Arm
with stockpin. Pokémon Brilliant Diamond was faster on PanVK.

## Queued locking without profiling on np136 2026-12-13

**I kept the release lock.** The first race missed only six refreshes
in 90 seconds. The second measured window also had no pauses over
100 ms, but the thermal guard stopped the game during the final
race check. I excluded that launch from the release comparison.

| Grand Prix | fps | One refresh | Late frames | Missed refreshes | p99 ms | Longest ms | Peak CPU / case °C |
|---|---|---|---|---|---|---|---|
| [A](results/bench-mkgp-np136-ticket-clean-a-r1-112205.json) | 59.95 | 99.89% | 6 | 6 | 16.68 | 33.35 | 86.25 / 49.12 |
| [B, thermal stop](results/bench-mkgp-np136-ticket-clean-b-r1-114234.json) | 59.78 | 99.65% | 19 | 22 | 16.69 | 83.31 | 89.58 / 49.97 |

Both used Mario Kart Stadium, 50cc Grand Prix, 12 karts, Smart
Steering, 1× handheld, PanVK 5m, the same 121 settings and 9,034
cached pipelines. Neither Eden profiling nor the external CPU/GPU
sampler ran. I checked each interval against the original SurfaceFlinger
timestamps. The two 90-second windows contain 5,396 and 5,380 frames.
The [first start](shots/mkgp-np136-ticket-clean-a-driving.png) shows second place and the
[second start](shots/mkgp-np136-ticket-clean-b-driving.png) fourth place. See the second lap in
[run A](shots/mkgp-np136-ticket-clean-a-end.png) and [run B](shots/mkgp-np136-ticket-clean-b-end.png).
Traffic, items and the start boost can vary.

A began at 33.43 °C case temperature and B at 33.67 °C. The host saved
B’s frame data at 11:42:34 EST. The guard paused the game at 11:42:40
when the CPU crossed 89.5 °C. The [run with external counters](#mario-kart-with-queued-locking-on-np136-2026-12-13)
also came close to both limits. These observations leave the thermal
cost of polling uncertain. One passing drive is insufficient to
replace the [five-minute release result](#grand-prix-on-eden-rp4-np130-2026-12-13).

I restored np137 and verified that its native library matches np130.
The installed APK, production source diff and all 170 original save,
cache and settings files passed verification. The 89.5 °C CPU and
50.5 °C case limits remain in place.

## Integer output checks in Mario Kart and Link’s Awakening 2026-12-13

One emulator fix affected two different graphics paths. Mario Kart
packs reflection data through an integer render target. Link’s
Awakening uses one for the image stored with a save. On PanVK, the
[typed outputs in np45](#mk8d-overbright-white-shine-fixed-eden-rp4-np45-2026-12-11-night)
preserved both.

| Starting grid | Pure white in kart box | Near white in kart box | Near white in scene |
|---|---|---|---|
| [PanVK, np44](shots/mk8d-np44-intro6.png) | 1,274 | 1,688 | 2.128% |
| [PanVK, np45](shots/mk8d-np45-intro6.png) | 0 | 0 | 0.781% |
| [Arm, earlier capture](shots/mk8d-stock-intro5.png) | 437 | 559 | 2.200% |

The stock capture still shows bright white on the cap and a different
position for the other racers. I corrected the earlier claim that it
matched np45. These archived images cannot establish how the stock
driver handled the original data.

For [Link’s Awakening](#la-autosave-thumbnail-fixed-by-np45s-integer-outputs),
compare the second save slot [with the fix](shots/la-thumb4-menu.png)
and the third slot [with it turned off](shots/la-thumb6-menu.png).
Both saves came from the same spot in Mabe Village. The lower half
of the third thumbnail is black and the upper half is noise. The
[final menu](shots/la-thumb7-menu.png) shows the restored village image.

To repeat the count, run
`python3 -I harness/mk8d_highlights.py shots/mk8d-{np44-intro6,np45-intro6,stock-intro5}.png`
in a shell with brace expansion. The [script](harness/mk8d_highlights.py)
uses the 800-pixel-wide captures from the harness. The box spans
x = 340–459 and y = 280–380 inclusive. Pure white requires 255
on all three channels. Near white includes all pixels with each
channel at least 250. The scene percentage excludes the top 25
rows. Road lights, items and flashes can enter the box. Compare
the images before drawing conclusions from the counts.

## Grand Prix with queued event waits on np138 2026-12-13

Four 30-second Grand Prix samples delivered **7,176 frames and 59.79 fps**
on each version. The [release](#grand-prix-on-eden-rp4-np130-2026-12-13)
missed 28 refreshes across 24 late frames. The new code missed the
same number across 28 late frames. Its longest frame took 33.34 ms,
down from 99.98 ms. The shorter windows on both versions had zero
stalls over 100 ms. They leave the long-race question open.

| Build | First window fps | Second window fps | One refresh | Late | Longest ms | Peak CPU / case °C |
|---|---|---|---|---|---|---|
| np122 A | [60.02](results/bench-mkgp-np122-mask-a-r1-063111.json) | [59.52](results/bench-mkgp-np122-mask-a-r2-063149.json) | 99.58% | 15 | 33.37 | 86.51 / 48.35 |
| np122 B | [59.75](results/bench-mkgp-np122-mask-b-r1-063915.json) | [59.85](results/bench-mkgp-np122-mask-b-r2-063951.json) | 99.75% | 9 | 99.98 | 84.48 / 48.63 |
| np138 A | [59.92](results/bench-mkgp-np138-event-split-a-r1-115336.json) | [59.59](results/bench-mkgp-np138-event-split-a-r2-115414.json) | 99.55% | 16 | 33.34 | 87.99 / 49.41 |
| np138 B | [59.65](results/bench-mkgp-np138-event-split-b-r1-120955.json) | [59.99](results/bench-mkgp-np138-event-split-b-r2-121033.json) | 99.67% | 12 | 33.34 | 88.41 / 49.26 |

Both new races began cooler, at 35.23 and 34.29 °C case temperature
versus 35.46 and 35.58 °C. Both peaked higher. These runs provide
no evidence that the event wait lowers device temperature. All four
launches used 1× handheld, 50cc Mario Kart Stadium with 12 karts,
Smart Steering and PanVK 5m. The new runs matched all 121 settings
and the same 9,034 pipelines. I verified every new interval against
SurfaceFlinger. No extra sampler ran and neither launch hit the guard.

### Visual check

In A, the [opening](shots/mkgp-np138-event-split-a-driving.png) and
[banked turn](shots/mkgp-np138-event-split-a-r1.png) had zero and one pure-white pixel
in the [kart box](#integer-output-checks-in-mario-kart-and-links-awakening-2026-12-13).
The [final shot](shots/mkgp-np138-event-split-a-end.png) caught an overturned kart and
flying coins. Near-white pixels covered 46.57% of the scene. This
isolated image cannot tell us whether the flash lasted too long.
In B, the [grid](shots/mkgp-np138-event-split-b-driving.png),
[turn](shots/mkgp-np138-event-split-b-r1.png) and [second lap](shots/mkgp-np138-event-split-b-end.png)
each had zero pure-white pixels in the box. None of the six
screenshots establishes correctness throughout the full race.

### Emulator change and verification

The [np138 patch](eden/experiments/np138.patch) keeps the queue from
[np136](#queued-locking-without-profiling-on-np136-2026-12-13)
and changes the wait when another core has the lock. A waiter monitors the counter address and
uses ARM64 WFE when its turn is still pending. A wakeup always leads
to another acquire check. I verified this sequence in the Android
library. This changes no guest settings or driver code.

The [queue and reservation test](eden/experiments/test_np136.py)
passed five consecutive times on the ARM64 host. A standalone NDK
build of its C++ test also passed on the Retroid. Each run included
200,000 successful updates and a counter wraparound check. The np139
recovery APK contains the same native library as np130.

## Grand Prix on Eden RP4 np138 2026-12-13

**I kept the queued lock with event waits.** Over five minutes of
driving per build, Mario Kart delivered 95 more frames with np138.
The longest frame fell from 633.13 to 66.64 ms. The number of late
frames rose by three, but they cost 95 fewer display refreshes.
The new average is **59.77 fps**, still short of 60.

| Five minutes per build | np130 code | np138 |
|---|---|---|
| Frames | 17,838 | 17,933 |
| Average fps | 59.45 | 59.77 |
| One refresh | 99.61% | 99.59% |
| Late frames | 70 | 73 |
| Missed refreshes | 170 | 75 |
| Frames over 100 ms | 6 | 0 |
| Longest frame | 633.13 ms | 66.64 ms |
| 99th percentile | 16.69 ms | 16.69 ms |
| Mean CPU temperature during windows | 78.75 °C | 80.23 °C |
| Peak guard CPU / case | 86.51 / 48.63 °C | 88.41 / 49.48 °C |

### Continuous driving

| 90-second drive | fps | One refresh | Late | Missed refreshes | Longest ms | CPU / case peak °C |
|---|---|---|---|---|---|---|
| [np122 A](shots/mkgp-np122-mask-steady-a-end.png) | [58.61](results/bench-mkgp-np122-mask-steady-a-r1-065449.json) | 99.41% | 31 | 127 | 633.13 | 85.02 / 48.01 |
| [np130 B](shots/mkgp-np130-mask-steady-b-end.png) | [59.85](results/bench-mkgp-np130-mask-steady-b-r1-082503.json) | 99.72% | 15 | 15 | 33.34 | 84.86 / 48.29 |
| [np138 A](shots/mkgp-np138-event-clean-a-end.png) | [59.61](results/bench-mkgp-np138-event-clean-a-r1-123516.json) | 99.31% | 37 | 37 | 33.36 | 86.64 / 49.48 |
| [np138 B](shots/mkgp-np138-event-clean-b-end.png) | [59.91](results/bench-mkgp-np138-event-clean-b-r1-130055.json) | 99.85% | 8 | 10 | 66.64 | 87.38 / 49.12 |

The [old native library](#grand-prix-on-eden-rp4-np130-2026-12-13)
was identical in np122 and np130. The two continuous drives with
that library averaged 59.23 fps. The np138 pair averaged 59.76.
The [four shorter windows](#grand-prix-with-queued-event-waits-on-np138-2026-12-13)
averaged 59.79 on both versions. I pooled every display interval
from these six windows per build using [frame_pacing.py](harness/frame_pacing.py)
with target 60. I checked the new intervals against Android’s display
timestamps. External CPU and GPU sampling, Eden profiling and the
rejected np132 and np136 locks are excluded.

**How to read the change.** Six pauses in the first old 90-second
race cost 94 refreshes. The other old race had no pause over 100 ms.
The gain depends heavily on those infrequent stalls. Four launches
without a long pause do not establish that the issue is gone.
The mean CPU temperature uses all 302 old and 307 new benchmark
samples. Peak readings come from a separate guard throughout each
launch. The two long runs started at 32.98 and 32.93 °C case
temperature on the old code and 33.43 °C on both new launches.
There was no thermal stop with np138. These were separate drives
with cooldowns. They do not test a whole cup or sustained heat.

**Controls.** All 121 logged settings matched. Each race used
Mario Kart Stadium in 50cc Grand Prix, 12 karts, Smart Steering,
PanVK 5m, identical starting caches with 9,034 pipelines, 1×
handheld output and no generated frames. Both [A](shots/mkgp-np138-event-clean-a-driving.png)
and [B](shots/mkgp-np138-event-clean-b-driving.png) reached lap two. Traffic and item
effects differed. The four captures from these two drives had zero
pure-white pixels in the [kart box](#integer-output-checks-in-mario-kart-and-links-awakening-2026-12-13).
The bright impact during a shorter run remains a single sample.

**Scope.** The [np138 patch](eden/experiments/np138.patch) is part
of [Eden RP4](eden/rp4-tuning.diff). It orders requests to the shared
exclusive monitor on Android ARM64 and lets waiting cores use a
hardware event. It does not change the simulated CPU clock, game
speed, resolution, driver or any saved profile. Eden also uses the
monitor for system operations when a game runs natively.

## Kakariko on Eden RP4 np138 2026-12-13

The two walks in front of the shops averaged **27.50 fps** with
79.04% of frames on the 30 fps cadence.
The [same route on the previous code](#kakariko-on-eden-rp4-np130-2026-12-13)
averaged 27.39 fps and 78.76% on cadence. This is a regression
check on native execution. Neither version held a steady 30.

| Main road | fps | Two refreshes | p99 ms | Longest ms | GPU busy | Peak CPU / case °C |
|---|---|---|---|---|---|---|
| [np122](results/bench-botw-np122-shops-verify-a-r1-070100.json) | 27.61 | 80.83% | 50.00 | 66.64 | 92.7% | 88.16 / 46.73 |
| [np130](results/bench-botw-np130-shops-verify-b-r1-083113.json) | 27.16 | 76.65% | 50.00 | 83.31 | 93.1% | 83.97 / 46.47 |
| [np138 A](results/bench-botw-np138-shops-verify-a-r1-130950.json) | 27.11 | 78.27% | 50.00 | 66.64 | 89.8% | 88.32 / 47.53 |
| [np138 B](results/bench-botw-np138-shops-verify-b-r1-132254.json) | 27.89 | 79.79% | 66.64 | 66.65 | 89.6% | 85.39 / 46.27 |

I used the existing BotW 1.9.0 setup with NCE, 1× handheld output,
the 30 fps target, PanVK 6g AFBC with 16 tiler heaps, the same
initial shader files and 6,044 cached pipelines. All 121 logged
settings matched. The game can vary its internal render resolution.
Each launch used a disposable copy of the same Kakariko save. Both
new 20-second walks passed the HUD and view checks.

- A began at 35.52 °C case temperature. The scene shifted by 1.50%
  and 1.00% of screen width from the reference at the
  [start](shots/botw-np138-shops-verify-a-r1-pre.png) and [end](shots/botw-np138-shops-verify-a-r1-end.png).
- B began at 34.29 °C. The shifts at the
  [start](shots/botw-np138-shops-verify-b-r1-pre.png) and [end](shots/botw-np138-shops-verify-b-r1-end.png)
  were 1.00% and 0.25%.

I checked each of the 1,102 new intervals against the raw
display timestamps. Ten lasted at least four refreshes, up from six
on the earlier pair. No guest fault or thermal stop appeared.
This small sample does not replace the [four-walk reference](#kakariko-frame-waits-2026-12-12)
in the library table. The [Grand Prix improvements](#grand-prix-on-eden-rp4-np138-2026-12-13)
do not establish a general fps gain for games using NCE.

After both games I verified the installed np138 APK, the source
patch and all 170 original settings, cache and save files. The
device returned to sleep with profiling off.

## Render pass settings across five games 2026-12-13

I compared 26 saved runs on Eden RP4 np46 to see which games benefited
from the same group of settings. **Paper Mario had the clearest improvement
in frame pacing.** In the castle courtyard, on-time frames rose from
65.71% to 78.81%. The 99th percentile fell from 200 to 83 ms. LEGO
improved slightly. Tears of the Kingdom ran closer to 30 fps, but the
share of frames lasting two refreshes fell slightly.

The controls and tests used different starting profiles in each game.

- [Paper Mario](#same-switches-on-paper-marios-castle-2026-12-12),
  [LEGO](#same-recipe-on-lego-horizon-2026-12-12) and
  [Tears of the Kingdom](#same-switches-on-tears-of-the-kingdom-2026-12-12)
  added `rp4_lazy_wfi`, `rp4_lazy_clear`, `rp4_defer_clear` and
  `rp4_wfi_noquery` to profiles already using `rp4_wfi_noevent`.
  Paper Mario used Arm with stockpin. The others used PanVK 5m.
- [Mario Kart](#same-switches-on-mk8d-grand-prix-2026-12-12) added all
  five together. I omitted the first window of every race because it
  could include the menus and countdown. The remaining windows predate
  the driving checks. The longest interval increased from 233 to 317 ms.
- [BotW](#botw-190-render-pass-knobs-from-lasmbw-24--283-2026-12-12)
  added all five plus the experimental fragment barrier and attachment
  load settings. The tests included 87 intervals lasting at least four
  refreshes out of 1,310, up from 51 out of 1,160. This was an earlier
  shrine test on PanVK 5m. The two extra settings stayed out of the
  recommended profile.

The [old timer](#mario-kart-grand-prix-at-720p-cpu-settings-and-a-timing-correction-np47-2026-12-12)
could include about 127 earlier timestamps and discarded intervals of
a second or more. The first two metrics use every interval saved in
the linked files. For the last four columns I removed the first 127
intervals **from each file** to check how much the lead-in affected
the comparison. This also discards some valid intervals. Neither
calculation recovers missing stalls or verifies the scene boundaries.
These historical comparisons leave the current library scores unchanged.

| Setting | Captures | All fps | All on time | Remaining intervals | Remaining fps | Remaining on time | Remaining p99 ms |
|---|---|---|---|---|---|---|---|
| Paper Mario control | [cfg-a-castle](results/bench-pm-np46-cfg-a-castle-043332.json) / [cfg-b-castle](results/bench-pm-np46-cfg-b-castle-044550.json) | 24.92 | 65.71% | 892 | 23.77 | 62.44% | 233.24 |
| Paper Mario test | [knobs-a-castle](results/bench-pm-np46-knobs-a-castle-043941.json) / [knobs-b-castle](results/bench-pm-np46-knobs-b-castle-045159.json) | 28.64 | 78.81% | 1,086 | 28.35 | 78.36% | 99.96 |
| LEGO control | [cfg-a](results/bench-lego-np46-cfg-a-034459.json) / [cfg-b](results/bench-lego-np46-cfg-b-035956.json) | 27.47 | 79.67% | 1,030 | 27.48 | 79.42% | 50.00 |
| LEGO test | [knobs-a](results/bench-lego-np46-knobs-a-034845.json) / [knobs-b](results/bench-lego-np46-knobs-b-040342.json) / [knobs-c](results/bench-lego-np46-knobs-c-041914.json) / [knobs-d](results/bench-lego-np46-knobs-d-042645.json) | 27.87 | 82.66% | 2,133 | 27.89 | 82.47% | 49.99 |
| Tears of the Kingdom control | [cfg-a](results/bench-totk-np46-cfg-a-053308.json) / [cfg-b](results/bench-totk-np46-cfg-b-053915.json) | 29.21 | 68.63% | 1,139 | 29.37 | 72.78% | 50.00 |
| Tears of the Kingdom test | [knobs-a](results/bench-totk-np46-knobs-a-053613.json) / [knobs-b](results/bench-totk-np46-knobs-b-054217.json) | 29.79 | 67.83% | 1,151 | 29.85 | 67.68% | 50.00 |
| BotW control | [base-c](results/bench-botw-np46-base-c-022655.json) / [base-d](results/bench-botw-np46-base-d-024613.json) | 24.14 | 50.60% | 906 | 24.19 | 50.88% | 83.30 |
| BotW test | [WCDN-c](results/bench-botw-np46-WCDN-c-024221.json) / [WCDN-d](results/bench-botw-np46-WCDN-d-030139.json) | 28.30 | 59.85% | 1,056 | 28.01 | 59.28% | 66.65 |
| Mario Kart control | [cfg-a-r2](results/bench-mkgp-np46-cfg-a-r2-045634.json) / [cfg-a-r3](results/bench-mkgp-np46-cfg-a-r3-045709.json) / [cfg-b-r2](results/bench-mkgp-np46-cfg-b-r2-050545.json) / [cfg-b-r3](results/bench-mkgp-np46-cfg-b-r3-050621.json) | 47.04 | 73.09% | 5,580 | 47.30 | 73.82% | 33.34 |
| Mario Kart test | [knobs-a-r2](results/bench-mkgp-np46-knobs-a-r2-050110.json) / [knobs-a-r3](results/bench-mkgp-np46-knobs-a-r3-050147.json) / [knobs-b-r2](results/bench-mkgp-np46-knobs-b-r2-051019.json) / [knobs-b-r3](results/bench-mkgp-np46-knobs-b-r3-051055.json) | 50.48 | 82.17% | 5,864 | 50.97 | 83.19% | 33.34 |

To reproduce the table, concatenate the `frametimes_ms` lists within
each row, once intact and once with each list sliced at index 127.
Pass each concatenation to [summarize](harness/frame_pacing.py) with a
target of 60 for Mario Kart and 30 for the others. On-time intervals
last one refresh for 60 fps and two for 30 fps. These comparisons
measure the combined settings. They cannot attribute the change to
any single switch.

## Kakariko vertex constants by draw size 2026-12-13

The [first-buffer driver](#kakariko-vertex-shader-tests-on-np130-2026-12-13)
reached the temperature limit during its second walk. I tested whether
the CPU could copy fewer constants and still save GPU work on the
larger draws. The [Dual experiment](panvk/README.md#choose-vertex-constant-promotion-by-draw-size)
builds two versions of the same vertex shader. For eligible direct
draws at or above the cutoff, the CPU supplies values from the first
uniform buffer to the GPU’s fast uniform table. Smaller draws keep
ordinary GPU loads. The cutoff counts vertices or indices times
instances. It counts repeated indices each time.

I used BotW 1.9.0 on Eden RP4 np138 with NCE and 1× handheld output.
All 121 logged settings matched. The game still controls its
[internal resolution](#kakariko-render-resolution). Each launch
used a fresh copy of the same village save, 6,044 pipelines and
[the same inputs](harness/bench_botw_plateau.sh). Each row covers
20 seconds of walking in front of the shops. The GPU sampled at
836 MHz throughout. A frame is on time at two display refreshes.
The last column gives the peaks sampled by Android’s thermal service
over the entire launch, including loading. The guard pauses at a CPU
reading of 89.5 °C, a case reading of 50.5 °C or thermal status 4.

### Single walks

Launch A used the regular 6g AFBC h16 driver. B built the new pipeline
cache. The cache grew from 24,241,689 to 28,861,497 bytes, an
extra 4.41 MiB. Eden took 8.34 seconds from the pipeline count to
the cache write in B and 1.87 seconds in A. C, D and F each started
with a verified copy of B’s cache and took 1.81–1.95 seconds.
The case sensor read 34.24–34.29 °C before each launch. C disabled
vertex promotion while keeping both programs and the experimental
fragment constant code. E stopped before loading because the save
selection image failed the match threshold. I verified the selection,
added a second reference at the same threshold and retried as F.

The two short 512-input trials averaged **27.78 fps** with 81.40% of
1,113 intervals on time. Four took at least four refreshes. The
[warm-cache control](shots/botw-np138-shops-dual-off-c-r1-end.png)
finished 5.38% of a screen width away from D according to the
[scenery check](harness/botw_kakariko_view.py). That limits the
comparison. The earlier [np138 release walks](#kakariko-on-eden-rp4-np138-2026-12-13)
ranged from 27.11 to 27.89 fps on this road.

| Launch and minimum inputs | View | fps | Two refreshes | Early / late | ≥4 refreshes | p99 ms | Longest ms | GPU busy | Peak CPU / case °C |
|---|---|---|---|---|---|---|---|---|---|
| A · Release | [Start](shots/botw-np138-shops-size-control-a-r1-pre.png) / [End](shots/botw-np138-shops-size-control-a-r1-end.png) | [27.26](results/bench-botw-np138-shops-size-control-a-r1-133357.json) | 78.94% | 3 / 112 | 1 | 50.00 | 66.64 | 92.7% | 84.14 / 46.33 |
| B · 512 | [Start](shots/botw-np138-shops-dual-512-b-r1-pre.png) / [End](shots/botw-np138-shops-dual-512-b-r1-end.png) | [27.59](results/bench-botw-np138-shops-dual-512-b-r1-134512.json) | 82.10% | 2 / 97 | 2 | 49.99 | 66.65 | 90.6% | 86.61 / 46.93 |
| C · Off | [Start](shots/botw-np138-shops-dual-off-c-r1-pre.png) / [End](shots/botw-np138-shops-dual-off-c-r1-end.png) | [27.04](results/bench-botw-np138-shops-dual-off-c-r1-135713.json) | 75.42% | 11 / 122 | 8 | 66.65 | 66.65 | 92.3% | 84.51 / 46.13 |
| D · 512 | [Start](shots/botw-np138-shops-dual-512-d-r1-pre.png) / [End](shots/botw-np138-shops-dual-512-d-r1-end.png) | [27.96](results/bench-botw-np138-shops-dual-512-d-r1-140823.json) | 80.71% | 14 / 94 | 2 | 50.00 | 66.65 | 92.5% | 86.13 / 46.20 |
| F · 256 | [Start](shots/botw-np138-shops-dual-256-f-r1-pre.png) / [End](shots/botw-np138-shops-dual-256-f-r1-end.png) | [27.71](results/bench-botw-np138-shops-dual-256-f-r1-142133.json) | 80.18% | 11 / 99 | 3 | 50.02 | 83.31 | 92.3% | 84.62 / 46.13 |

### Consecutive walks

Launch G used the 512 cutoff and B’s cache. Launch I used the
regular 6g driver and its own warm cache. The case sensor read
33.57 °C before both launches. The cache load times were 1.91 and
1.98 seconds respectively. Each launch included two consecutive walks.
I pooled the presentation intervals within each launch using
[frame_pacing.py](harness/frame_pacing.py).

The 512 cutoff delivered **27.97 fps** with 81.88% on time.
The regular driver delivered **27.30 fps** with 78.32% on time.
Two of 1,120 intervals in G lasted at least four refreshes.
The regular driver had four such intervals in 1,093. Mean absolute timing error was
3.056 ms in G and 3.679 ms in I. At the four checkpoints
the largest scenery shift between launches was 4.88% of screen width.
The starting view matched exactly at the resolution of the scenery
check. Differences in framing, moving characters and lighting during
the walks could account for some of the gap.

| Launch and minimum inputs | View | fps | Two refreshes | Early / late | ≥4 refreshes | p99 ms | Longest ms | GPU busy | Peak CPU / case °C |
|---|---|---|---|---|---|---|---|---|---|
| G1 · 512 | [Start](shots/botw-np138-shops-dual-512-g-r1-pre.png) / [End](shots/botw-np138-shops-dual-512-g-r1-end.png) | [27.86](results/bench-botw-np138-shops-dual-512-g-r1-143358.json) | 81.18% | 10 / 95 | 1 | 50.01 | 66.64 | 91.8% | 87.44 / 47.33 |
| G2 · 512 | [Start](shots/botw-np138-shops-dual-512-g-r2-pre.png) / [End](shots/botw-np138-shops-dual-512-g-r2-end.png) | [28.09](results/bench-botw-np138-shops-dual-512-g-r2-143421.json) | 82.56% | 11 / 87 | 1 | 49.99 | 66.64 | 92.3% | 87.44 / 47.33 |
| I1 · Release | [Start](shots/botw-np138-shops-size-control-i-r1-pre.png) / [End](shots/botw-np138-shops-size-control-i-r1-end.png) | [27.21](results/bench-botw-np138-shops-size-control-i-r1-150215.json) | 78.90% | 3 / 112 | 3 | 50.00 | 66.65 | 92.6% | 83.63 / 46.86 |
| I2 · Release | [Start](shots/botw-np138-shops-size-control-i-r2-pre.png) / [End](shots/botw-np138-shops-size-control-i-r2-end.png) | [27.39](results/bench-botw-np138-shops-size-control-i-r2-150238.json) | 77.74% | 9 / 113 | 1 | 50.00 | 66.64 | 92.2% | 83.63 / 46.86 |

As a broader check, I pooled all four 512 walks (B, D and both G
windows). They averaged **27.88 fps** with 81.64% on time.
For four regular walks, I used A, both windows from launch I and the
[earlier 34.29 °C control](results/bench-botw-np138-shops-verify-b-r1-132254.json).
They averaged **27.44 fps** with 78.84% on time.
These totals include the two-walk comparison above and mix launch
conditions, including the cache rebuild in B.

### Excluded comparison

The first two-walk release test, H, also started at 33.57 °C. Its
starting view matched G within 0.88% of the screen width. By the end
of the first walk the fire and guard had moved across the screen.
Both middle checkpoints failed the scenery comparison in both
directions. The launch measured 27.34 fps with 78.98% on time.
I excluded it from both comparisons and repeated the release
test with the original settings.

| Launch and minimum inputs | View | fps | Two refreshes | Early / late | ≥4 refreshes | p99 ms | Longest ms | GPU busy | Peak CPU / case °C |
|---|---|---|---|---|---|---|---|---|---|
| H1 · Release | [Start](shots/botw-np138-shops-size-control-h-r1-pre.png) / [End](shots/botw-np138-shops-size-control-h-r1-end.png) | [27.29](results/bench-botw-np138-shops-size-control-h-r1-144731.json) | 78.75% | 7 / 109 | 7 | 66.64 | 66.65 | 91.7% | 84.94 / 46.86 |
| H2 · Release | [Start](shots/botw-np138-shops-size-control-h-r2-pre.png) / [End](shots/botw-np138-shops-size-control-h-r2-end.png) | [27.39](results/bench-botw-np138-shops-size-control-h-r2-144755.json) | 79.20% | 7 / 107 | 5 | 50.02 | 66.65 | 93.5% | 84.94 / 46.86 |

### How much work changed

The [counter reader](panvk/experiments/dual_counts.py) used consecutive
reports from one driver worker inside each timed walk. It excluded
screenshots and partial intervals at either end. Each percentage is
the share of eligible work that used the second program. Words count
requested vertex table entries. Repeated work and cache reuse mean
these counts cannot establish memory traffic.

| Launch and minimum inputs | Sample seconds | Eligible draws | Selected draws | Selected inputs | Selected words |
|---|---|---|---|---|---|
| B · 512 | 13.910 | 1,835,008 | 39.60% | 87.13% | 38.06% |
| C · Off | 14.282 | 1,835,008 | 0.00% | 0.00% | 0.00% |
| D · 512 | 13.877 | 1,835,008 | 40.07% | 87.41% | 38.52% |
| F · 256 | 13.821 | 1,835,008 | 60.69% | 96.49% | 58.54% |
| G1 · 512 | 13.852 | 1,835,008 | 39.70% | 87.15% | 38.16% |
| G2 · 512 | 15.626 | 2,097,152 | 39.63% | 87.17% | 38.10% |

Across B and D, the 512 cutoff covered **87.27%** of eligible inputs
at **38.29%** of the vertex words. Lowering it to 256 covered 96.49%
at 58.54% of the words. The driver resolved 3.10 million words
per second in F versus 2.34 million in D and 0.85 million in C.
Those separate five-second counter samples bracket the walk more
loosely and include fragment work. F had an 83.31 ms frame and
showed no clear advantage over 512.

### Verification and decision

All three 512 launches reached CPU thermal status 3 briefly. Launch G
had two such readings in 92 samples. The guard recorded 87.44 °C in G
and 83.63 °C in I. The separate [benchmark sampler](harness/bench.py)
reads the CPU thermal zone at different times. Its highest readings
during those walks were 88.2 and 85.6 °C respectively. No launch in
the tables triggered a thermal stop.

The [HUD check](harness/botw_kakariko_hud.py) passed at every recorded
endpoint. I saw the shops, grass, fire, shadows and characters in the
expected places, with no obvious new rendering error. No new emulator
errors, guest faults, GPU job failures or device loss appeared. These
short checks leave longer play and other games unverified.

I checked each recorded frame interval against the Android presentation
timestamps, rebuilt the original first-buffer and Dual libraries byte
for byte and tested the [selector](panvk/experiments/test_dual.py)
and [counter reader](panvk/experiments/test_dual_counts.py). The
[regular BotW profile](configs/per-game-rp4/01007EF00011E000.ini)
remains on 6g AFBC h16. I removed the experimental archive and
verified the installed np138 APK and all 170 original configuration,
shader and save files.

**Keep the regular driver.** The two-walk gain was 0.67 fps and
3.56 percentage points on time. Across the four walks per driver,
the gap narrowed to 0.44 fps and 2.80 points. The extra CPU heat,
larger cache and remaining gap to steady 30 fps make the instrumented
build a trial. The most useful result for another driver experiment
is that across all four 512 walks, selecting 39.75% of eligible draws
covered 87.22% of inputs at 38.21% of the vertex table words.

## GPU time settings across eight games 2026-12-13

**Keep the global setting at Normal.** Mario Kart and Wonder were the
clearest cases for a per-game change. In Kirby, Medium cost 3.63 fps and
16.78 percentage points of on-time frames. In the Pokémon room and Mabe
Village the differences between settings were small.

I rechecked **45 archived capture windows** with the
[frame pacing tool](harness/frame_pacing.py). Each cell gives **pooled
fps / frames on time** for the stated test cadence. I divided the total
frame count by the total presentation time within each cell and counted
frames on one display refresh at 60 or two at 30. A dash means no
comparable capture here. These are historical tests in different scenes
and builds. They do not replace the current [library results](STATUS.md).

| Game and scene | Test fps | Normal | Medium | High |
|---|---|---|---|---|
| Mario Kart 8 Deluxe, staff ghost | 60 | 35.13 / 56.83% | — | 59.11 / 99.07% |
| Super Mario Bros. Wonder, opening | 60 | 47.79 / 75.00% | 50.07 / 80.45% | 49.97 / 80.08% |
| Hades, first room | 60 | 56.48 / 93.84% | 56.75 / 94.50% | — |
| Kirby and the Forgotten Land, first island | 30 | 29.43 / 87.96% | 25.80 / 71.18% | — |
| Paper Mario, opening dialogue | 30 | 25.73 / 24.06% | 25.18 / 24.70% | — |
| Link’s Awakening, Mabe Village | 60 | 48.21 / 76.27% | 48.11 / 75.64% | 48.33 / 76.27% |
| Pokémon Brilliant Diamond, downstairs | 60 | 59.15 / 98.70% | 59.32 / 98.92% | 59.20 / 98.84% |
| Breath of the Wild, early shrine | 30 | — | 20.95 / 17.97% | 20.38 / 15.46% |

The [np138 profiles](configs/OPTIMIZATION_PROFILES.md) select High
for Mario Kart and Medium for Wonder. Eden's `fast_gpu_time` setting
changes the GPU timestamps the game reads. It leaves the device clock
alone. In np138 the compiled default is Medium. Wonder selects that
local default explicitly. Other games can inherit the global Normal
setting even though their INI files contain a different value.

- [Mario Kart](#mk8d-repeatable-bench-and-fast_gpu_time-high--60-fps-2026-12-12)
  used four Normal replays and three High replays, three windows each.
  The staff ghost has no AI opponents and reaches different places at
  different speeds. The [five-minute Grand Prix result](#grand-prix-on-eden-rp4-np138-2026-12-13)
  includes many subsequent changes.
- [Wonder, Hades, Kirby and Paper Mario](#fast_gpu_time-and-present-path-knobs-on-the-open-titles-2026-12-08)
  used the opening tests. Wonder used the same 200% speed limit for
  these tests. Paper Mario was in opening dialogue on Arm. Its low
  on-time percentages reflect alternating short and long intervals.
- [Link’s Awakening and Pokémon](#fast_gpu_time-on-la-and-pbd-2026-12-09)
  used official Eden and Eden RP4 respectively. The 59.8 fps Medium
  capture in Link’s Awakening ended on the wake-up screen. I excluded
  it and retained the 48.11 fps walk. Pokémon ended indoors.
- [Breath of the Wild](#botw-the-game-picks-20-fps-itself-edens-gpu-thread-is-the-real-limit-2026-12-10-night)
  still requested every third refresh on both tested settings. Those
  early shrine checks predate the game update used in Kakariko.

<details>
<summary>Individual capture windows by GPU timing setting</summary>

| Game | Normal | Medium | High |
|---|---|---|---|
| Mario Kart 8 Deluxe | [41.18](results/bench-mkghost-g0-r1-234422.json) [39.09](results/bench-mkghost-g0-r2-234455.json) [29.72](results/bench-mkghost-g0-r3-234528.json) [32.67](results/bench-mkghost-g0b-r1-001927.json) [37.86](results/bench-mkghost-g0b-r2-001959.json) [30.48](results/bench-mkghost-g0b-r3-002032.json) [46.33](results/bench-mkghost-g0c-r1-002604.json) [36.08](results/bench-mkghost-g0c-r2-002637.json) [29.93](results/bench-mkghost-g0c-r3-002709.json) [40.14](results/bench-mkghost-g0d-r1-003644.json) [29.46](results/bench-mkghost-g0d-r2-003717.json) [29.60](results/bench-mkghost-g0d-r3-003750.json) | — | [59.33](results/bench-mkghost-g2-r1-234840.json) [59.41](results/bench-mkghost-g2-r2-234913.json) [59.09](results/bench-mkghost-g2-r3-234946.json) [58.31](results/bench-mkghost-g2c-r1-003033.json) [59.86](results/bench-mkghost-g2c-r2-003106.json) [58.62](results/bench-mkghost-g2c-r3-003140.json) [58.96](results/bench-mkghost-g2x-r1-001439.json) [59.26](results/bench-mkghost-g2x-r2-001512.json) [59.16](results/bench-mkghost-g2x-r3-001546.json) |
| Super Mario Bros. Wonder | [47.85](results/bench-smbw-5m-c-093359.json) [47.73](results/bench-smbw-fgt0-b-094854.json) | [50.00](results/bench-smbw-fgt1-094256.json) [50.15](results/bench-smbw-fgt1-b-095148.json) | [49.97](results/bench-smbw-fgt2-094550.json) |
| Hades | [56.48](results/bench-sv-hfgt0-hades-095726.json) | [56.75](results/bench-sv-hfgt1-hades-095958.json) | — |
| Kirby and the Forgotten Land | [29.43](results/bench-sv-kfgt0-kirby-100234.json) | [25.80](results/bench-sv-kfgt1-kirby-100505.json) | — |
| Paper Mario | [25.73](results/bench-pmfgt0-100833.json) | [25.18](results/bench-pmfgt1-101151.json) | — |
| Link’s Awakening | [48.22](results/bench-off-la-fgt0-022240.json) [48.20](results/bench-off-la-fgt0-023000.json) | [48.11](results/bench-off-la-fgt1-021744.json) | [48.23](results/bench-off-la-fgt2-022012.json) [48.42](results/bench-off-la-fgt2-022733.json) |
| Pokémon Brilliant Diamond | [59.16](results/bench-rp4pbd-fgt0-023648.json) [59.15](results/bench-rp4pbd-fgt0-024335.json) | [59.35](results/bench-rp4pbd-fgt1-023217.json) [59.28](results/bench-rp4pbd-fgt1-023904.json) | [59.35](results/bench-rp4pbd-fgt2-023433.json) [59.06](results/bench-rp4pbd-fgt2-024120.json) |
| Breath of the Wild | — | [20.95](results/bench-botw-np32-fgt1-195330.json) | [20.38](results/bench-botw-np32-fgt2-195723.json) |

</details>

## PanVK job dependencies in Wonder 2026-12-13

The effect of a driver change depended on Eden’s query handling.
I pooled the two archived opening runs on each side of each comparison.
The cells show **fps / frames on one refresh**, followed by the two
capture links. Compare within a row.

| Driver | Previous build or disabled | Trial or enabled |
|---|---|---|
| 5d and 5e | 43.90 / 63.65% ([43.86](results/bench-smbw-5d-stat-211814.json) [43.95](results/bench-smbw-5d-b-212109.json)) | 43.69 / 63.05% ([43.64](results/bench-smbw-5e-stat-220338.json) [43.74](results/bench-smbw-5e-b-220633.json)) |
| 5s | 49.96 / 80.00% ([49.94](results/bench-smbw-5s-cd0-043739.json) [49.98](results/bench-smbw-5s-cd0-044328.json)) | 50.70 / 81.80% ([50.61](results/bench-smbw-5s-cd1-043444.json) [50.79](results/bench-smbw-5s-cd1-044034.json)) |
| 5t | 52.74 / 86.46% ([52.60](results/bench-smbw-5t-cd0-052250.json) [52.87](results/bench-smbw-5t-cd0-052840.json)) | 52.85 / 86.76% ([52.84](results/bench-smbw-5t-cd1-051954.json) [52.86](results/bench-smbw-5t-cd1-052545.json)) |

- [5d and 5e](#super-mario-bros-wonder-on-panvk-builds-5b--5d-2026-12-07)
  compared the existing driver with a version that skipped a job joining
  two dependencies when one had already finished. Only 89 of 5,856 joins
  per second qualified. The change stayed out.
- [5s and 5t](#panvk-project-where-smb-wonders-gpu-time-goes-2026-12-09)
  each compared the same driver with direct compute dependencies disabled
  and enabled. The rendering job can wait on the compute job when it
  already covers the other dependencies. On official Eden with 5s this
  raised the average by 0.74 fps. On Eden RP4 with 5t and query results
  deferred to fences, the difference was 0.11 fps and the runs overlapped.
  Both the app and the driver's eligibility rules changed between rows.

## Kakariko uniform cache and GPU job slots 2026-12-13

I tested two ways to reduce driver work in the village. J, K, L and M
used the [Dual driver at 512 inputs](#kakariko-vertex-constants-by-draw-size-2026-12-13)
with driver profiling enabled. The [job table patch](panvk/README.md#look-up-gpu-jobs-by-number)
indexes jobs by number, avoiding repeated table scans. It preserves the
255 usable job numbers, the order of allocation, the lock and completion
rules. It cannot make a full table hold more jobs.

Each capture covers a 20-second walk past the shops on Eden RP4 np138,
BotW 1.9.0, NCE, 1× handheld output and the 30 fps frame pacer. BotW can
vary its [internal resolution](#kakariko-render-resolution). I checked
all 121 logged settings, the selected archive, the vertex cutoff, 6,044
pipelines, the village HUD and the frame intervals against SurfaceFlinger.
GPU samples stayed at 836 MHz. On time means two display refreshes.
Temperature peaks come from the thermal service across the launch,
including loading. The guard pauses at 89.5 °C CPU, 50.5 °C case or
thermal status 4.

### Diagnostic walks

- **J** used the ordinary Dual driver with its uniform copy cache. **K**
  used the same driver and pipeline cache with the copy cache disabled.
  Pipeline loading took 2.01 and 1.95 seconds. The two launches started
  at 33.33 and 33.52 °C on the case sensor.
- **L** built the pipeline cache for the indexed driver in 8.48 seconds.
  The fire was absent, the lighting changed and the [scenery check](harness/botw_kakariko_view.py)
  rejected the end view against J. I excluded its 28.99 fps from comparisons.
- **M** used that driver's warmed cache and loaded it in 1.94 seconds.
  Both indexed launches started at 33.57 °C. Compared with J, the start
  and end views shifted by 0.75% and 3.75% of the width for K, and
  1.25% and 3.25% for M.

| Launch | View | fps | On time | Early / late | ≥4 refreshes | p99 ms | Longest ms | GPU busy | Peak CPU / case °C |
|---|---|---|---|---|---|---|---|---|---|
| J · Dual | [Start](shots/botw-np138-shops-dual-512-prof-j-r1-pre.png) / [End](shots/botw-np138-shops-dual-512-prof-j-r1-end.png) | [28.19](results/bench-botw-np138-shops-dual-512-prof-j-r1-151701.json) | 84.40% | 8 / 80 | 1 | 50.00 | 66.66 | 93.6% | 83.66 / 45.62 |
| K · Cache off | [Start](shots/botw-np138-shops-dual-512-bypass-k-r1-pre.png) / [End](shots/botw-np138-shops-dual-512-bypass-k-r1-end.png) | [27.84](results/bench-botw-np138-shops-dual-512-bypass-k-r1-152822.json) | 80.07% | 14 / 97 | 4 | 50.00 | 66.65 | 91.9% | 83.86 / 46.20 |
| L · Indexed, warmup | [Start](shots/botw-np138-shops-dual-512-slots-l-r1-pre.png) / [End](shots/botw-np138-shops-dual-512-slots-l-r1-end.png) | [28.99](results/bench-botw-np138-shops-dual-512-slots-l-r1-154159.json) | 79.83% | 38 / 79 | 0 | 49.99 | 50.00 | 92.1% | 88.10 / 46.07 |
| M · Indexed | [Start](shots/botw-np138-shops-dual-512-slots-m-r1-pre.png) / [End](shots/botw-np138-shops-dual-512-slots-m-r1-end.png) | [27.96](results/bench-botw-np138-shops-dual-512-slots-m-r1-160242.json) | 83.75% | 5 / 86 | 1 | 50.00 | 66.65 | 93.4% | 88.87 / 46.07 |

### Driver counters

The [reader](panvk/experiments/prof_intervals.py) averages the reported
rates by elapsed time. It accepts only complete two-second intervals
inside the timed part of each walk. These are process-wide counters.
Each pair of reports must come from the same thread, but the reporting
thread can change between intervals. The per-worker [draw counters](panvk/experiments/dual_counts.py)
also confirmed similar work. Across J, K and M, 39.47–39.82% of eligible
draws met the cutoff, covering 87.05–87.27% of their inputs.

| Launch | Intervals / seconds | Uniform copies/s | MB/s | Reported hits/s | Draws/s | Draw ms/s | Submit ms/s | Job system calls/s | Full table attempts/s |
|---|---|---|---|---|---|---|---|---|---|
| J | 8 / 16.045 | 209,548 | 28.56 | 0 | 137,796 | 224.9 | 404.6 | 1,410 | 932 |
| K | 7 / 14.022 | 206,532 | 28.12 | 0 | 135,601 | 217.1 | 389.9 | 1,355 | 887 |
| L | 7 / 14.048 | 211,047 | 28.80 | 0 | 139,286 | 232.2 | 448.8 | 1,451 | 1,023 |
| M | 7 / 14.040 | 207,275 | 28.23 | 0 | 136,047 | 224.2 | 358.7 | 1,282 | 828 |

**Keep the uniform copy cache.** Kakariko showed zero hits per second
at the profiler's reporting precision. Bypassing it changed 28.19 to
27.84 fps and 84.40% to 80.07% on time. This was one walk per setting.
In [Wonder on 5d](#super-mario-bros-wonder-on-panvk-builds-5b--5d-2026-12-07),
the driver recorded about 98,000 hits per second. Those builds and
scenes differ. The evidence supports keeping the default.

**Submission time fell in M.** Compared with J, elapsed time inside
submission calls dropped from 404.6 to 358.7 ms per second. This
includes GPU waits. A full table can be cleared by reclaiming completed
jobs without blocking. These counters cannot isolate CPU time spent
scanning slots. On these two profiled walks the average fell by
0.23 fps and on-time frames fell by 0.65 percentage points.

### Consecutive walks without profiling

I compared the [previous Dual launch G](#consecutive-walks) against
launch N with only the indexed job table added. Both used the 512
cutoff and their own verified warm caches. Cache loading took 1.91
and 1.92 seconds respectively. Both launches started at 33.57 °C on
the case sensor. The [four scenery comparisons](harness/botw_kakariko_view.py)
passed in both directions. The largest horizontal difference was 2.75%
of the image width. The fire, buildings, tree, ground and HUD remained
visible. More of the road was in shadow at the end of N2.

| Launch | View | fps | On time | Early / late | ≥4 refreshes | p99 ms | Longest ms | GPU busy | Peak CPU / case °C |
|---|---|---|---|---|---|---|---|---|---|
| G1 · Dual | [Start](shots/botw-np138-shops-dual-512-g-r1-pre.png) / [End](shots/botw-np138-shops-dual-512-g-r1-end.png) | [27.86](results/bench-botw-np138-shops-dual-512-g-r1-143358.json) | 81.18% | 10 / 95 | 1 | 50.01 | 66.64 | 91.8% | 87.44 / 47.33 |
| G2 · Dual | [Start](shots/botw-np138-shops-dual-512-g-r2-pre.png) / [End](shots/botw-np138-shops-dual-512-g-r2-end.png) | [28.09](results/bench-botw-np138-shops-dual-512-g-r2-143421.json) | 82.56% | 11 / 87 | 1 | 49.99 | 66.64 | 92.3% | 87.44 / 47.33 |
| N1 · Indexed | [Start](shots/botw-np138-shops-dual-512-slots-n-r1-pre.png) / [End](shots/botw-np138-shops-dual-512-slots-n-r1-end.png) | [27.91](results/bench-botw-np138-shops-dual-512-slots-n-r1-162258.json) | 83.90% | 3 / 87 | 0 | 49.99 | 50.02 | 94.4% | 88.84 / 47.60 |
| N2 · Indexed | [Start](shots/botw-np138-shops-dual-512-slots-n-r2-pre.png) / [End](shots/botw-np138-shops-dual-512-slots-n-r2-end.png) | [27.86](results/bench-botw-np138-shops-dual-512-slots-n-r2-162321.json) | 82.80% | 6 / 90 | 2 | 49.99 | 66.66 | 92.9% | 88.84 / 47.60 |

**Keep the installed 6g AFBC h16 driver.** Pooled over two consecutive
walks, indexing changed **27.97 to 27.89 fps** and **81.88% to 83.35%**
on time. There were fewer early frames (21 to 9) and late frames
(182 to 177). Both launches still had two frames that took four refreshes.
The thermal service CPU peak rose from 87.44 to 88.84 °C. The independent
one-second benchmark samples peaked at 88.2 and 89.1 °C. Neither launch
triggered the guard. One launch per build cannot establish a repeatable
pacing improvement or a temperature difference.

The [ordinary 6g control I](#consecutive-walks) averaged 27.30 fps
with 78.32% on time and a thermal service CPU peak of 83.63 °C.
Comparing it to N changes both the shader selection and job lookup.
No trial met the steady 30 fps target. The emulator and driver logs had
no new error messages or failed GPU jobs. After each launch I verified
the original profile, save and shader caches. The test driver archives
and property overrides were removed.

## Kakariko vertex shader samples and tiler waits 2026-12-13

The [Dual driver](#kakariko-vertex-constants-by-draw-size-2026-12-13)
gained about half a frame per second in the village. I measured how
much vertex shader work its 512-input cutoff covers and whether a
different selection rule could save more. The [sampling patch](panvk/README.md#sample-vertex-shaders-per-draw)
applies on top of Dual. It logs one in 256 direct draws with the
draw's input count and the compiler's statistics for both versions of
its vertex shader.

Launch P was one 20-second walk past the shops on Eden RP4 np138,
BotW 1.9.0, NCE and 1× handheld output, with the 512 cutoff and a
cold pipeline cache. It averaged [27.61 fps](results/bench-botw-np138-shops-dual-512-vs-sample-p-r1-165346.json)
over 553 frames with a 50.00 ms 99th percentile and a 66.65 ms longest
frame. The GPU was 90.5% busy at 836 MHz. The village HUD was visible
at the [start](shots/botw-np138-shops-dual-512-vs-sample-p-r1-pre.png)
and [end](shots/botw-np138-shops-dual-512-vs-sample-p-r1-end.png).
The build logs every sample, so its fps does not compare with release
walks. The profile, save, shader caches and driver were verified after
the launch.

### What the samples show

The [20-second window](results/trace/botw-np138-shops-vs-sample/summary.json)
holds 8,716 sampled draws with 7,391,896 inputs, 848 per draw. 8,508
draws had a second shader version. Load and store instructions set
the compiler's cost estimate for every sampled shader. Weighted by
inputs, the [estimate](results/trace/botw-np138-shops-vs-sample/study.json)
is 28.76 cycles per input with ordinary loads and 20.18 if every
eligible draw used the promoted version, 29.84% less. No promoted
version had more spills, a higher cost or a fuller uniform table than
its ordinary version. An eligible draw asks for 28.84 table words on
average.

Each row promotes the draws at or above the cutoff. Words are the
uniform table entries the CPU must supply. The last column is the
smallest share of words any rule could use to reach the same saving,
choosing draws by saving per word.

| Cutoff, inputs | Draws promoted | Words supplied | Share of the full saving | Fewest words for that saving |
|---|---|---|---|---|
| 128 | 70.93% | 68.45% | 98.29% | 67.41% |
| 256 | 60.48% | 58.32% | 95.79% | 57.59% |
| 512 | 39.77% | 38.25% | 84.91% | 35.45% |
| 1,024 | 24.96% | 24.28% | 73.22% | 23.10% |
| 2,048 | 8.78% | 8.53% | 46.25% | 7.86% |
| 4,096 | 4.10% | 3.98% | 31.11% | 3.82% |

The pair of shaders with the most inputs covers 26.5% of them. It is
a depth-only pass with no varying shader, and promotion takes its
position shader from 62 instructions and 13 loads and stores to 55
and 6. Passes with one colour target hold 55.8% of sampled inputs,
six targets 38.7%, eight 4.1% and two 1.4%.

The driver's exact counters cover 14.028 seconds of the same walk.
The [samples agree with them](results/trace/botw-np138-shops-vs-sample/check.json):
39.80% of sampled eligible draws met the cutoff against 39.47% exact,
87.28% of inputs against 87.07% and 38.29% of words against 37.93%.
One sample from a second worker thread was excluded.

**The size cutoff is already close to the best rule.** At 512 it
captures 84.91% of the available saving, an estimated quarter of all
vertex shader cycles, and uses 38.25% of the words where the best
possible rule needs 35.45%. That cut produced
[0.44 to 0.67 fps](#kakariko-vertex-constants-by-draw-size-2026-12-13).
Vertex shader cost does not set the frame rate here.

### What the vertex and tiler slot waits for

The [np89 trace](#cpu-and-gpu-queues-on-np89) recorded 57,619 GPU jobs
in four seconds of this road. Its tools attributed only the fragment
slot's waits. [`analyze.py`](tools/atrace/analyze.py) now takes a slot
name and [`stacks.py`](tools/atrace/stacks.py) reads `RP4_SLOT`. With
`vtc` they attribute the vertex and tiler slot's waits and add what
the blamed job itself waited for. The default output is unchanged.

| Slot | Jobs | Running ms | Waiting for submissions ms | Waiting for dependencies ms |
|---|---|---|---|---|
| Fragment | 25,053 | 2,168 | 23 | 1,808 |
| [Vertex and tiler](results/trace/botw-np89-shops-samples/queues-vtc.txt) | 25,162 | 2,878 | 34 | 1,078 |
| Compute and copies | 5,135 | 728 | 449 | 2,812 |

The vertex and tiler slot ran for 72% of the four seconds and waited
on other jobs for 27%. At about 27.5 fps that is 9.8 ms of waiting
per frame. Reaching 30 fps needs about 3 ms per frame. The
[call sites](results/trace/botw-np89-shops-samples/stacks-vtc.txt)
of the jobs it waited on:

| Job the slot waited on | ms in 4 s | Of which the job waited on fragment work |
|---|---|---|
| Buffer cache upload that interrupts a pass | 323.3 | 78.4 |
| Buffer cache upload at the start of a submission | 253.7 | 123.4 |
| Image download | 157.5 | 157.5 |
| Query result copy | 158.5 | 60.9 |
| Compute dispatch | 66.2 | 57.3 |
| Buffer to image copy | 30.1 | 27.2 |
| Render passes | 88.8 | 31.8 |

Buffer cache uploads account for 577 ms, about 5.2 ms per frame. Each
upload is a copy job on the compute slot. Render passes recorded
after it wait for it, and it waits for earlier work. These are
estimates from completion events and overlap with fragment slot time,
so removing a wait does not return all of it. The next test writes
eligible uploads into the buffer from the CPU and skips the copy job.

## Writing buffer uploads from the CPU 2026-12-13

The [wait analysis](#what-the-vertex-and-tiler-slot-waits-for) blamed
buffer uploads for about 5 ms of vertex and tiler waiting per frame
in Kakariko. Each upload is a GPU copy from staging memory into one
of Eden's cached buffers. The [np141 experiment](eden/experiments/np141.patch)
keeps those buffers mapped and adds `rp4_direct_upload`, off by
default. With it on, Eden writes an update into the buffer from the
CPU and queues no copy when all of these hold:

- no command recorded this frame reads or writes that part of the
  buffer, including an earlier queued upload;
- the GPU has finished every submission that touched it in the last
  three frames that used the buffer, tracked in 64-byte blocks;
- the GPU has finished everything older that touched the buffer.

Any other upload takes the existing copy path. `debug.eden.direct_log`
reports how uploads were routed and which binding asked for them.

### Kakariko road

All launches used BotW 1.9.0, NCE, 1× handheld output, the saved
profile, the 6g AFBC h16 driver and its release pipeline cache. Each
walk lasted 20 seconds past the shops on a fresh copy of the village
save, after cooling to a 33.6 °C case reading. On time means two
display refreshes. The GPU stayed at 836 MHz. np140 has the same
upload code as np141 without the per-binding report.

| Launch | Build | Setting | Walks in fps | Pooled fps | On time | Three refreshes | Four or more | Longest ms | GPU busy |
|---|---|---|---|---|---|---|---|---|---|
| [B](shots/botw-np140-shops-direct-b-r1-end.png) | np140 | Direct uploads, counters | [27.44](results/bench-botw-np140-shops-direct-b-r1-171808.json) / [27.11](results/bench-botw-np140-shops-direct-b-r2-171832.json) | 27.27 | 78.94% | 211 | 9 | 66.66 | 90.2% |
| [C](shots/botw-np141-shops-direct-c-r1-end.png) | np141 | Direct uploads, counters | [27.39](results/bench-botw-np141-shops-direct-c-r1-173142.json) | 27.39 | 78.83% | 106 | 3 | 66.64 | 92.8% |
| [E](shots/botw-np141-shops-control-e-r1-end.png) | np141 | Off | [27.21](results/bench-botw-np141-shops-control-e-r1-175226.json) / [27.11](results/bench-botw-np141-shops-control-e-r2-175250.json) | 27.16 | 77.76% | 229 | 4 | 66.65 | 92.4% |
| [D](shots/botw-np141-shops-direct-cssbo-d-r1-end.png) | np141 | Direct uploads and streamed compute storage | [16.16](results/bench-botw-np141-shops-direct-cssbo-d-r1-174314.json) / [15.98](results/bench-botw-np141-shops-direct-cssbo-d-r2-174338.json) | 16.07 | 2.48% | 178 | 421 | 199.92 | 94.4% |

The village HUD, shops, fire and villagers were visible at the start
and end of B, C and E, and I saw no rendering difference between
them. The [routing counters](results/trace/botw-np141-shops-direct/routes.json)
for C averaged 905 uploads per second, about 33 per frame:

| Binding that asked for the upload | Share of uploads | Written by the CPU | Used earlier this frame | GPU still using it |
|---|---|---|---|---|
| Compute storage buffer | 72.6% | 276.6/s | 48.1/s | 331.4/s |
| Vertex buffer | 24.3% | 79.3/s | 82.5/s | 57.6/s |
| Graphics storage buffer | 3.0% | 22.9/s | 0 | 4.6/s |
| Index buffer | 0.1% | 0.8/s | 0.3/s | 0.1/s |

42% of uploads went straight to the buffer. 43% were blocked because
a submission from the last three frames had not finished, and 14%
because the same bytes were already used earlier in the frame. The
GPU runs about a frame behind Eden here, so data rewritten every
frame qualifies about half the time.

**No gain.** Direct uploads measured 27.27 and 27.39 fps against
27.16 without them. That is inside the spread of walks on this road.
Eden records reorderable uploads into one command buffer per
submission, so removing 42% of the copies probably still leaves a copy
job in most submissions for the render passes to wait on. I did not
trace the GPU jobs on this build.

Launch D added the old `debug.eden.cssbo_stream` experiment, which
copies every read-only compute storage buffer of up to 64 KiB into
staging memory at each dispatch. It cut uploads to 372 per second and
the frame rate to **16.07 fps** with 421 intervals of four refreshes
or more. BotW binds these buffers far more often than it changes
them. Streaming them is not an option here.

### LEGO Horizon prologue

Both launches used the [matched prologue walk](#lego-prologue-on-the-saved-driver-2026-12-12)
on np141 with the saved profile, NCE, PanVK 5m and a copy of the save.

| Launch | Setting | fps | On time | Three refreshes | Longest ms | GPU busy |
|---|---|---|---|---|---|---|
| [Start](shots/lego-np141-direct-a-pre.png) / [End](shots/lego-np141-direct-a-end.png) | Direct uploads | [27.16](results/bench-lego-np141-direct-a-175724.json) | 77.39% | 117 | 66.65 | 80.8% |
| [Start](shots/lego-np141-control-a-pre.png) / [End](shots/lego-np141-control-a-end.png) | Off | [27.59](results/bench-lego-np141-control-a-180223.json) | 81.16% | 93 | 66.66 | 76.2% |

LEGO was slower with direct uploads, and its start view differs from
the control. The ground next to Aloy shows a second pale square and
black squares where the control has one pale square and a textured
pool. One launch per setting cannot rule out a timing difference in
the scene, so I treat it as a likely rendering fault.

A probable cause is in the driver. The G77 PanVK builds read uniform
values on the CPU when a draw is recorded, from any buffer that is
mapped. Eden's cached buffers were not mapped before this change. Once
they are, the driver can read a uniform while the copy that fills it
is still queued. I did not test that with the driver's CPU read
turned off.

**Not adopted.** The option stays out of the release. Eden RP4 np138
is reinstalled and matches the release APK. The Eden source tree
matches the [release patch](eden/rp4-tuning.diff) again. The BotW
and LEGO profiles, saves and shader caches were verified after each
launch, and the test properties are clear.

## Kakariko thread sampling and game thread scheduling 2026-12-13

After the [direct upload test](#writing-buffer-uploads-from-the-cpu-2026-12-13)
the GPU was still idle for about 8% of the Kakariko walk. I checked
whether the kernel's handling of finished GPU jobs, or a wait for a
free CPU, could account for that. All launches used release np138,
PanVK 6g AFBC h16, NCE, 1× handheld and the usual copy of the save.

[`harness/diag_sched.sh`](harness/diag_sched.sh) runs on the device
before and after a walk. It reads each thread's run time, the time
it spent runnable without a CPU and its number of run slices, plus
the idle-state counters of every core. [`tools/sched_delta.py`](tools/sched_delta.py)
prints the difference. The [summary](results/trace/botw-np138-shops-sched/threads.json)
is in the repo and the raw samples stay local.

### Threads during a release walk

| Thread | Running | Runnable, no CPU | Slices per second | Run per slice µs | Wait per slice µs |
|---|---|---|---|---|---|
| Eden GPU thread | 80.1% | 4.3% | 1,711 | 468 | 25 |
| Vulkan worker | 47.1% | 10.1% | 4,122 | 114 | 25 |
| Game thread 2 | 28.2% | 13.2% | 2,198 | 128 | 60 |
| Game thread 1 | 26.5% | 17.0% | 3,413 | 78 | 50 |
| Game thread 0 | 25.7% | 14.8% | 2,993 | 86 | 49 |
| Mali job completion workers, all | 38.1% | 7.5% | 10,752 | 35 | 7 |

Percentages are of one core over a 28.65 s window. The kernel
finishes GPU jobs on three or four worker threads. Together they
use 38% of one core, and a worker starts 7 µs after it is woken on
average. No kernel thread was near a full core. The four small cores
were 60–68% idle. Each core entered an idle state deeper than the
lightest at most 66 times per second, so slow wake-ups from deep idle
are rare. Kernel-side job handling does not explain the idle GPU time.

The Eden GPU thread ran for 80% of a core. At 27.4–28.2 fps that is
about 29 ms of CPU time per frame, against 33.3 ms available at 30
fps. The GPU was 92–94% busy in the same walks. Both stages are
within about a tenth of the limit, so a faster GPU alone would not
give a steady 30 fps here.

The game threads were the ones waiting for a CPU. Each ran for about
a quarter of a core and spent half as long again runnable without
one, in 2,200 to 3,400 short slices per second.

### Mario Kart's scheduling options in Kakariko

Mario Kart's profile raises the priority of the three game threads,
polls for 8 µs before an idle game thread sleeps and waits up to
16,384 iterations for a guest lock. I set the same three options in
a temporary BotW profile (`rp4_guest_priority`, `rp4_idle_us=8`,
`rp4_guest_spins=16384`) and verified them in the log. The game
threads ran at nice −16.

| Launch | Profile | fps | At two refreshes | Late intervals | One refresh | p99 ms | Longest ms | GPU busy | Peak CPU °C |
|---|---|---|---|---|---|---|---|---|---|
| [Start](shots/botw-np138-shops-diag-q-r1-pre.png) / [End](shots/botw-np138-shops-diag-q-r1-end.png) | Release | [27.44](results/bench-botw-np138-shops-diag-q-r1-182034.json) | 81.24% | 102 | 1 | 50.00 | 66.64 | 92.8% | 84.3 |
| [Start](shots/botw-np138-shops-diag-r-r1-pre.png) / [End](shots/botw-np138-shops-diag-r-r1-end.png) | Release | [28.24](results/bench-botw-np138-shops-diag-r-r1-183401.json) | 80.18% | 89 | 23 | 50.02 | 66.64 | 94.4% | 89.0 |
| [Start](shots/botw-np138-shops-sched-t-r1-pre.png) / [End](shots/botw-np138-shops-sched-t-r1-end.png) | Three options, walk 1 | [27.54](results/bench-botw-np138-shops-sched-t-r1-184840.json) | 74.95% | 112 | 26 | 66.65 | 83.32 | 92.2% | 84.5 |
| [Start](shots/botw-np138-shops-sched-t-r2-pre.png) / [End](shots/botw-np138-shops-sched-t-r2-end.png) | Three options, walk 2 | [28.14](results/bench-botw-np138-shops-sched-t-r2-184916.json) | 75.31% | 100 | 39 | 66.64 | 83.31 | 91.7% | 90.6 |

The two release walks average 27.84 fps and so do the two walks with
the options. With the options, fewer intervals lasted exactly two
refreshes, 23 intervals lasted four refreshes or more against 7, and
the longest grew from 66.6 to 83.3 ms. The game threads' wait for
a CPU fell to 7–9%, and the wait moved to the graphics threads: the
fence thread went from 4.6% to about 21%, the timing thread from
0.6% to about 10% and the Vulkan worker from 10.1% to about 14%. The
peak CPU column covers each timed window. The thermal guard stopped
the game just after the second walk at 90.4 °C with Android thermal
status 4. The village HUD was visible in every
screenshot.

The second release walk averaged 0.8 fps more than the first. That
came from 23 one-refresh intervals that followed late ones, and it
had 89 late intervals against 102. I count late intervals, and
treat the averages of single walks as equal within about 0.5 fps.

**Not adopted for BotW.** The options stay in Mario Kart's profile
alone. The profile, save and shader cache were restored and verified
after each launch. One earlier launch with the options stopped at
the bench script's own priority check before any measurement.

## Kakariko compute dispatches and the passes they interrupt 2026-12-13

BotW runs its own compute shaders between draws. Each dispatch ends
the open render pass, and the next draw reopens it with a reload of
every attachment. An [earlier trace](#kakariko-gpu-timing-and-submission-boundaries-2026-12-12)
counted about 14 passes per frame ending this way. Eden already has
a second command buffer that runs before the main one, used for
buffer uploads. A dispatch recorded there would not interrupt the
pass. That is only correct when nothing recorded earlier in the same
batch produced the dispatch's inputs or read its outputs.

The [np142 probe](eden/experiments/np142.patch) changes no rendering.
For every dispatch it logs whether a pass was open, whether any bound
buffer range was used earlier in the batch by something other than a
dispatch, whether a sampled image is a current render target, whether
the GPU has ever written a sampled image, and whether an image needed
an upload. It applies to np138 source and logs with
`debug.eden.direct_log=1`.

One [Kakariko walk](results/bench-botw-np142-shops-disp-u-r1-190326.json)
on np142 with the log on averaged 27.91 fps with the GPU 92.0% busy.
The [start](shots/botw-np142-shops-disp-u-r1-pre.png) and
[end](shots/botw-np142-shops-disp-u-r1-end.png) views show the village
HUD. The [counts](results/trace/botw-np142-shops-disp/dispatches.json)
cover the last 24 seconds of the log, which include the walk.

| Per frame | Count |
|---|---|
| Compute dispatches | 22.8 |
| Dispatches that end an open pass | 15.4 |
| Of those, sampling a current render target | 6.3 |
| Of those, binding a buffer range used earlier in the batch | 2.6 |
| Of those, sampling an image the GPU has written | 15.4 |
| Of those, with no dependency the probe can see | 0 |

Nine compute pipelines account for all of it. Each binds 12 or 13
storage buffers, writes 3 to 8 of them and samples 4 images.

At least 41% of the interrupting dispatches cannot move, because
they sample a target the open pass is drawing into. The game needs
that pass stored first. The rest all sample images that the GPU
wrote at some point. The flag is permanent, so the probe cannot say
whether the write happened in the same batch. Moving them would need
a per-batch record of image writes.

I did not build that. The [slot analysis](#what-the-vertex-and-tiler-slot-waits-for)
charged compute dispatches with 66 ms of vertex and tiler waiting in
four seconds, about 0.6 ms per frame. The reloads cost fragment time,
and the fragment slot is not the one that paces this scene. Moving
at most 59% of the dispatches would recover less than half a
millisecond per frame on the pacing slot.

np138 is reinstalled and its hash matches the release APK. The Eden
source tree matches the [release patch](eden/rp4-tuning.diff). The
profile, save and shader cache were restored and verified after the
walk.

## LEGO Horizon socket polling and wake delays 2026-12-13

LEGO Horizon's prologue runs at 27–29 fps with the GPU only 72–83%
busy, so I ran the [thread capture](#kakariko-thread-sampling-and-game-thread-scheduling-2026-12-13)
on it. All walks used the [matched prologue walk](#lego-prologue-on-the-saved-driver-2026-12-12),
PanVK 5m, NCE, 1× handheld and a copy of the save.

### What the capture showed

On release np138 the three game threads each ran for about 25% of a
core and waited for a CPU for another 27%. Three socket service
threads used 54% of a core between them in about 5,400 slices per
second each. Offline, the game should not need them.

The [np143 probe](eden/experiments/np143.patch) counts every emulated
service call with `debug.eden.ipc_log=1`. The game called the socket
service's `Poll` between 2,900 and 5,800 times per second, depending
on the walk. Every sampled call
asked for one descriptor, number 0, readable, with no timeout, and
got back "nothing ready" at once.

The cause is in Eden. The game creates two event descriptors at
startup. Eden's `EventFd` is a stub that reports success with
descriptor 0, which is never allocated. A game thread then waits on
it for a wake-up. Eden's `Poll` returns immediately for an
unallocated descriptor, so the thread calls again without pause.

### Two fixes

np143 also has a simple fix behind `debug.eden.bsd_wait=1`: a poll
on an unallocated descriptor pauses 4 ms before it returns. Poll
calls fell to about 205 per second.

The [np144 build](eden/experiments/np144.patch) implements the event
descriptor behind `debug.eden.eventfd=1`. It is backed by a host
event descriptor, so the game can poll, read and write it, and the
waiting thread sleeps until it is signalled. The socket threads
dropped to 0% and the game played normally in the
[prologue](shots/lego-np144-ev-o-end.png), as in the
[release view](shots/lego-np144-off-j-end.png).

"Scheduling options" are Mario Kart's three: game threads at higher
priority, an 8 µs idle poll and a 16,384 iteration lock wait.

| Build | Setting | fps | p99 ms | Longest ms | GPU busy | Peak CPU °C | Socket threads | Game threads waiting | GPU thread wait per slice µs |
|---|---|---|---|---|---|---|---|---|---|
| np138 | Release | [27.01](results/bench-lego-np138-diag-a-191003.json) | 66.65 | 83.30 | 78.5% | 80.0 | 54.4% | 26.9% | 69.4 |
| np143 | Release, call counter on | [28.79](results/bench-lego-np143-ipc-a-191720.json) | 49.99 | 66.64 | 81.7% | 88.1 | 48.9% | 18.3% | 29.1 |
| np143 | Release, call counter on | [26.64](results/bench-lego-np143-ipc-b-192346.json) | 66.65 | 83.31 | 73.3% | 82.6 | 54.1% | 26.5% | 70.7 |
| np143 | Release, call counter on | [27.11](results/bench-lego-np143-ipc-c-193031.json) | 66.64 | 83.32 | 80.2% | 85.7 | 54.6% | 25.7% | 58.0 |
| np143 | 4 ms wait, call counter on | [28.14](results/bench-lego-np143-wait-d-193646.json) | 49.99 | 66.65 | 81.9% | 83.3 | 6.6% | 16.6% | 34.1 |
| np143 | 4 ms wait | [24.99](results/bench-lego-np143-wait-e-194226.json) | 66.65 | 83.31 | 71.5% | 81.0 | 6.0% | 28.6% | 129.0 |
| np143 | Release | [28.84](results/bench-lego-np143-off-f-194805.json) | 49.99 | 50.00 | 81.2% | 87.2 | 61.6% | 17.4% | 25.6 |
| np143 | 4 ms wait | [26.24](results/bench-lego-np143-wait-g-195409.json) | 66.64 | 83.33 | 79.2% | 80.1 | 6.2% | 24.6% | 82.5 |
| np143 | Release | [28.56](results/bench-lego-np143-off-h-195959.json) | 49.99 | 50.00 | 80.9% | 90.0 | 49.9% | 17.6% | 28.0 |
| np144 | Scheduling options | [28.81](results/bench-lego-np144-mk-i-200624.json) | 49.99 | 66.65 | 81.7% | 86.9 | 63.7% | 8.6% | 35.9 |
| np144 | Release | [29.06](results/bench-lego-np144-off-j-201238.json) | 49.99 | 50.00 | 83.0% | 87.5 | 61.5% | 17.2% | 23.4 |
| np144 | Working event descriptor | [25.54](results/bench-lego-np144-ev-k-201852.json) | 66.65 | 116.63 | 73.3% | 80.1 | 0% | 23.9% | 103.2 |
| np144 | Event descriptor and options | [26.41](results/bench-lego-np144-evmk-l-202442.json) | 66.65 | 99.97 | 73.9% | 81.7 | 0% | 9.5% | 108.5 |
| np144 | Scheduling options | [28.21](results/bench-lego-np144-mk-m-203045.json) | 49.99 | 50.00 | 80.4% | 89.1 | 52.3% | 8.4% | 38.6 |
| np144 | Release | [28.56](results/bench-lego-np144-off-n-203659.json) | 49.99 | 50.01 | 80.4% | 90.3 | 48.4% | 17.7% | 28.1 |
| np144 | Working event descriptor | [28.14](results/bench-lego-np144-ev-o-204312.json) | 49.99 | 50.00 | 79.9% | 81.5 | 0% | 17.0% | 38.8 |
| np144 | Event descriptor and options | [28.21](results/bench-lego-np144-evmk-p-204926.json) | 50.00 | 66.65 | 76.3% | 82.4 | 0% | 7.3% | 53.0 |

The rows are in test order. Socket threads and waits are shares of
one core, and the game thread figure is the mean of the three.

| Setting | Walks | Mean fps |
|---|---|---|
| Release | 5 | 28.41 |
| Scheduling options | 2 | 28.51 |
| Event descriptor and options | 2 | 27.31 |
| Working event descriptor | 2 | 26.84 |
| 4 ms wait | 2 | 25.61 |

### What decides the frame rate

Neither fix raised the frame rate, and the simple wait lowered it.
Across all 17 walks the frame rate follows how long Eden's GPU thread
waits for a CPU each time it wakes. The nine walks at 39 µs or less
measured 28.1–29.1 fps. The eight at 53 µs or more measured 25.0–28.2,
and seven of those were at 27.1 or lower.

The busy socket loop costs half a core, and it also keeps the large
cores awake, so other threads start sooner. Walks with the loop
peaked at 86.7 °C at the CPU on average and walks without it at
81.4 °C. The five fastest walks all had the loop. The scheduling options halved the game threads' wait and
did not change the frame rate, so those threads are not what paces
the prologue.

**Not adopted.** The release stays on np138, which is reinstalled and
matches the release APK. The working event descriptor is the correct
emulation and runs cooler, so the patch is kept for a build that can
also keep wake-ups short without the loop. The Eden source tree
matches the [release patch](eden/rp4-tuning.diff), the test
properties are clear, and the LEGO profile matches the repo copy.
The profile and save were restored and verified after every walk.
The [per-walk summary](results/trace/lego-np144-sockets/runs.json)
has the figures in the table.

## LEGO Horizon parked cores and the all-cores request 2026-12-13

The [socket walks](#lego-horizon-socket-polling-and-wake-delays-2026-12-13)
split into a fast group and a slow group that no setting explained.
Sixteen more walks on the [np145 build](eden/experiments/np145.patch)
show what separates them: how often the kernel parks cores 6 and 7.
np145 is np144 plus an optional queue poll in Eden's GPU thread
(`debug.eden.gpu_spin_us`). The walk, driver and profile are the same
as before.

### Parked cores

This kernel takes large cores out of use when recent load looks low.
`/sys/devices/system/cpu/sched_isolated` lists the parked cores and
is readable from adb. It reads `6-7` on the home screen. A parked
core 7 is also held at 659 MHz, its lowest clock
(`/proc/perfmgr/boost_ctrl/cpu_ctrl/current_freq`).

Eden's threads may only run on cores 4–7, so with two of them parked
they share cores 4 and 5. A parked core sits in its deepest idle
state, and the share of time there matches the parked samples. One
walk had core 7 parked in 52% of samples and in deepest idle for
45.7% of the time.

| Setting | fps | p99 ms | GPU busy | Peak CPU °C | Socket threads | GPU thread wait per slice µs | cpu6 in deepest idle | cpu7 in deepest idle | Samples with a core parked |
|---|---|---|---|---|---|---|---|---|---|
| Event descriptor, 100 µs queue poll | [28.41](results/bench-lego-np145-evspin-a-205752.json) | 49.99 | 81.8% | 79.6 | 0.0% | 42.8 | 4.7% | 53.9% | – |
| Release | [26.96](results/bench-lego-np145-off-b-210317.json) | 66.64 | 80.5% | 84.8 | 54.2% | 67.2 | 16.6% | 61.6% | – |
| 100 µs queue poll | [28.81](results/bench-lego-np145-spin-c-210907.json) | 49.99 | 82.9% | 86.8 | 61.6% | 29.0 | 0.5% | 21.5% | – |
| Event descriptor, 100 µs queue poll | [28.36](results/bench-lego-np145-evspin-d-211457.json) | 50.00 | 81.2% | 82.2 | 0.0% | 37.9 | 5.4% | 45.5% | – |
| 100 µs queue poll | [27.31](results/bench-lego-np145-spin-e-212047.json) | 50.00 | 75.3% | 87.4 | 48.0% | 62.1 | 10.8% | 52.4% | – |
| Event descriptor, 300 µs queue poll | [25.64](results/bench-lego-np145-evspin3-f-212638.json) | 50.02 | 71.7% | 78.5 | 0.0% | 117.6 | 43.5% | 83.7% | – |
| Event descriptor | [28.44](results/bench-lego-np145-ev-g-213217.json) | 50.00 | 83.4% | 81.3 | 0.0% | 43.7 | 4.5% | 55.9% | – |
| Event descriptor, 100 µs queue poll | [25.52](results/bench-lego-np145-evspin-h-213756.json) | 66.64 | 75.6% | 79.3 | 0.0% | 106.4 | 43.4% | 85.3% | – |
| Event descriptor | [28.46](results/bench-lego-np145-ev-i-214335.json) | 49.99 | 80.1% | 80.5 | 0.0% | 41.1 | 6.9% | 48.6% | – |
| Event descriptor, 100 µs queue poll | [25.52](results/bench-lego-np145-evspin-j-214913.json) | 66.65 | 76.4% | 79.2 | 0.0% | 104.2 | 42.1% | 84.4% | – |
| Event descriptor, all cores requested | [28.71](results/bench-lego-np145-evdeiso-k-220000.json) | 49.99 | 82.9% | 79.1 | 0.0% | 17.3 | 1.8% | 10.9% | 0% of 97 |
| Event descriptor | [28.36](results/bench-lego-np145-ev-l-220503.json) | 49.99 | 80.5% | 82.6 | 0.0% | 39.3 | 4.9% | 45.7% | 52% of 98 |
| All cores requested | [28.74](results/bench-lego-np145-deiso-m-221029.json) | 49.99 | 83.7% | 87.6 | 62.7% | 25.9 | 0.5% | 6.4% | 0% of 97 |
| Release | [28.71](results/bench-lego-np145-off-n-221620.json) | 49.99 | 81.8% | 89.1 | 49.6% | 29.6 | 1.6% | 21.3% | 17% of 99 |
| Event descriptor | [27.99](results/bench-lego-np145-ev-o-222214.json) | 50.00 | 81.3% | 81.5 | 0.0% | 36.7 | 4.8% | 42.9% | 42% of 98 |
| Event descriptor, all cores requested | [29.06](results/bench-lego-np145-evdeiso-p-222805.json) | 49.99 | 82.6% | 82.4 | 0.0% | 19.3 | 3.3% | 9.1% | 0% of 98 |

The rows are in test order. The last column counts samples taken
four times a second during the timed walk; the first ten walks ran
before I added the sampler. Socket threads and the idle shares are
shares of the 25-second capture.

| Core 7 in deepest idle | Core 6 in deepest idle | Walks | fps |
|---|---|---|---|
| 84–85% | 42–44% | 3 | 25.52–25.64 |
| 52–62% | 11–17% | 2 | 26.96–27.31 |
| 43–56% | 4–7% | 6 | 27.99–28.46 |
| 21% | under 2% | 2 | 28.71–28.81 |
| 6–11%, all cores requested | under 4% | 3 | 28.71–29.06 |

This is why the socket busy loop looked helpful. Its half core of
load makes the kernel park less. The correct event descriptor
removes that load, so the cores are parked more often. All three
slowest walks had the event descriptor on.

The queue poll did nothing useful. Four walks with the event
descriptor and a 100 µs poll measured 28.41, 28.36, 25.52 and 25.52
fps, and the GPU thread's share of a core did not change.

### Asking for all cores

MediaTek's power service takes requests from adb without root. One
resource in its table, `0x00808000`, keeps every core in use for a
stated time. Android itself holds it while an app launches.

```
adb shell service call power_hal_mgr_service 22 i32 0 i32 1500000 i32 2 i32 8421376 i32 1
adb shell service call power_hal_mgr_service 23 i32 <handle from the first reply>
```

With the request held, no core was parked in any of 292 samples
across three walks. Those walks measured 28.71, 28.74 and 29.06 fps.
The GPU thread waited 17–26 µs per slice. The two walks that also
had the event descriptor waited 17 and 19 µs, the shortest of all 33
LEGO walks, and peaked at 79.1 and 82.4 °C. The two walks in those
batches that kept the socket loop peaked at 87.6 and 89.1 °C.

| Setting | Walks | Mean fps |
|---|---|---|
| Event descriptor, all cores requested | 2 | 28.89 |
| All cores requested | 1 | 28.74 |
| Event descriptor | 4 | 28.31 |
| 100 µs queue poll | 2 | 28.06 |
| Release | 2 | 27.84 |
| Event descriptor, 100 µs queue poll | 4 | 26.95 |
| Event descriptor, 300 µs queue poll | 1 | 25.64 |

Three walks with the request are too few to claim a gain over the
release's best walks. They do show the mechanism: with all cores
kept in use, the event descriptor no longer costs frame rate.

**Not adopted yet.** I stopped here to work on BotW. The
[np146 patch](eden/experiments/np146.patch) makes the same request
from inside Eden when a game sets `rp4_all_cores`. It builds but has
not run on the device. np138 is reinstalled and matches the release
APK. The profile and save were restored after every walk. The
[per-walk summary](results/trace/lego-np145-cores/runs.json) has the
figures in the table.

## Kakariko with all cores in use and CPU clocks at the top step 2026-12-13

Keeping every core in use and holding every CPU clock at its top
step did not change Kakariko's main road: **27.44 fps** against 27.34
and 27.14 on the release in the same hour. CPU speed is not what
limits this road.

I tested it because [LEGO Horizon](#lego-horizon-parked-cores-and-the-all-cores-request-2026-12-13)
slows down when the kernel parks cores 6 and 7, and the earlier
[Kakariko capture](#kakariko-thread-sampling-and-game-thread-scheduling-2026-12-13)
had core 6 in its deepest idle state for 30% of the walk.

All walks ran release np138 with the release profile, 1× handheld,
after a cool-down. The requests went to the power service from adb
when Eden started and were released at the end.
[`harness/power_request.sh`](harness/power_request.sh) makes the
same requests.

| Request | fps | Frames at two refreshes | GPU busy | GPU time per frame ms | Peak CPU °C | Samples with a core parked | GPU thread busy | GPU thread wait per slice µs | Game threads waiting |
|---|---|---|---|---|---|---|---|---|---|
| All cores requested | [27.36](results/bench-botw-np138-shops-cores-v-r1-224931.json) | 78.6% | 92.6% | 33.8 | 88.2 | 0 of 136 | 81.0% | 15.1 | 8.2% |
| All cores requested | [26.99](results/bench-botw-np138-shops-cores-v-r2-225006.json) | 75.9% | 90.1% | 33.4 | 88.8 | 0 of 136 | 74.6% | 12.1 | 7.8% |
| Release | [27.34](results/bench-botw-np138-shops-base-w-r1-230252.json) | 78.4% | 91.1% | 33.3 | 88.6 | 42 of 137 | 82.6% | 27.7 | 12.6% |
| Release | [27.14](results/bench-botw-np138-shops-base-w-r2-230328.json) | 77.3% | 92.5% | 34.1 | 91.0 | 49 of 137 | 73.1% | 25.0 | 11.1% |
| All cores requested, clocks held at the top step | [27.44](results/bench-botw-np138-shops-floor-x-r1-231425.json) | 79.3% | 92.7% | 33.8 | 86.4 | 0 of 136 | 78.5% | 16.6 | 8.8% |

The rows are in test order. Each run sampled the parked cores four
times a second. GPU time per frame is GPU busy share divided by the
frame rate. Thread figures are shares of one core over the 28-second
capture, and the game thread figure is the mean of the three.

The requests did what they should. No core was parked in 408
samples across the three walks that held them, against 91 of 274 on
the release. The GPU thread's wait per slice fell from 25–28 µs to
12–17 µs and the game threads' wait from 11–13% to 8–9%. The frame
rate and the share of frames at two refreshes stayed where they
were.

In every walk the GPU needed 33.3–34.1 ms per frame at its top clock
of 836 MHz. The budget for 30 fps is 33.3 ms. The road is limited by
GPU work, and faster or more available CPU cores cannot help until
that falls.

### Reading the CPU clocks

`scaling_cur_freq` is not the clock on this device. During the walk
with floors, the hardware nodes
(`/proc/cpufreq/MT_CPU_DVFS_LL`, `_L` and `_B`, file `cpufreq_freq`)
read 2.0, 2.6 and 2.6 GHz in all 136 samples.
`scaling_cur_freq` averaged 0.66, 1.38 and 1.58 GHz over the same
samples. It shows what the governor last asked for.

Without floors it also misled. With only the all-cores request it
read 659 MHz for core 7 in 684 of 686 samples, and on the release it
read 2.6 GHz, yet Eden's GPU thread was busy for 81.0% and 82.6% of
a core in the two first walks. The low readings in the
[SMB Wonder note](#stock-driver--big-core-pinning-toolsstockpin-2026-12-07)
and my 1.8 GHz average for Kakariko earlier today came from this
file and are not evidence of slow clocks.

A fixed loop pinned to one core confirms that the requests reach the
hardware: 1.12–1.13 s at 2.6 GHz and 1.84 s under a 1.54 GHz cap.

**No change to the release.** Two more walks were queued, the
release with hardware clock sampling and a 2.0 GHz cap on the large
cores. They did not run: the device dropped off USB at 23:18 during
the cool-down, idle at 36 °C. They ran the next morning, see
[release clocks, a clock cap and RAM](#release-clocks-a-clock-cap-and-ram). The thermal guard paused each run at
90.7–91.3 °C, 2–3 seconds after its last timed window, and the save
and profile were restored and verified after all three. The
[per-walk summary](results/trace/botw-np138-shops-clocks/runs.json)
has the figures in the table.

## Kakariko fragment waits on buffer uploads 2026-12-14

Buffer uploads in Kakariko wait for all earlier fragment work even
when no fragment shader reads the buffer. A replay of a saved job
trace puts the most that removing those waits can save at **6.0% of
GPU time per frame** (36.16 → 34.00 ms; 30 fps needs 33.33). Doing
the same for image downloads and compute dispatches raises the bound
to 12.5% (31.64 ms). np148 removes the upload waits in Eden behind
`rp4_frag_scope`, and np149 adds the downloads and dispatches behind
a test property. Both are built and tested off the device and
**neither has run on the device**, which has been off USB since
23:18 on 2026-12-13.

The lead came from a review I delegated to Gemini 4 Neon. I checked
each claim it rests on in the sources before building anything.

### Why the uploads wait

| Claim | Where I checked | Result |
|---|---|---|
| Eden ends every render pass with a barrier from the fragment stages to all commands | `Scheduler::EndRenderPass` | Confirmed. `debug.eden.rp_barrier=1` narrows it to fragment, transfer and compute, which still asks for the wait. |
| Every buffer copy records all commands → transfer before and transfer → all commands after | `BufferCacheRuntime::CopyBuffer` | Confirmed. |
| The upload command buffer ends with transfer → all commands at every submission | `Scheduler::SubmitExecution` | Confirmed. It is recorded even when no upload used the buffer. |
| The driver turns such a barrier into a wait on the last fragment job, and the request stays set until a slot 2 job takes it | PanVK 6g, `jm/panvk_vX_cmd_buffer.c` and `jm/panvk_vX_gpu_queue.c` | Confirmed. Overlapping render passes never clear it. A transfer source counts as possible fragment work. |
| BotW runs with `rp4_copy_vtxonly`, `rp4_query_nopre` and `rp4_query_nopost` off | BotW profile | Confirmed. `rp4_copy_vtxonly` ran once in the forest without a gain. The two query options were never tried in Kakariko. |

Buffer copies run as compute jobs on slot 2, so each one that picks
up the request waits for every fragment job sent before it.

### Replay of the saved trace

[`tools/atrace/replay.py`](tools/atrace/replay.py) rebuilds the GPU
schedule from a job trace. Every job keeps its traced run time and
its place in its slot's order. Each scenario removes one kind of
wait and the schedule is recomputed. The input is the np89 Kakariko
main road trace: 57,619 jobs and 110 frames in 4.0 s. With nothing
removed the replay gives 36.16 ms of GPU time per frame, against
36.36 ms per frame in the trace.

Run times do not grow when slots overlap more, so every figure is an
upper bound. "Bound" marks scenarios no safe change could reach.

| Scenario | GPU ms per frame | Change |
|---|---:|---:|
| As traced | 36.16 | |
| Early buffer copies skip fragment waits | 35.19 | −2.7% |
| In-order buffer copies skip fragment waits | 35.27 | −2.4% |
| All buffer copies skip fragment waits | **34.00** | **−6.0%** |
| Buffer and query copies skip fragment waits | 33.77 | −6.6% |
| Those and compute dispatches | 32.83 | −9.2% |
| Those and image downloads | 32.60 | −9.8% |
| Those, dispatches and downloads | 31.64 | −12.5% |
| Every slot 2 job skips fragment waits (bound) | 31.42 | −13.1% |
| Vertex and tiler jobs skip slot 2 waits (bound) | 29.82 | −17.5% |
| Vertex and tiler jobs skip fragment waits (bound) | 36.02 | −0.4% |
| No waits between slots (bound) | 26.16 | −27.6% |

Slot 2 jobs held by fragment work alone, over the 4 s:

| Kind | Jobs | With a fragment wait | Held, ms |
|---|---:|---:|---:|
| In-order buffer copies | 1,624 | 446 | 1,315.9 |
| Early buffer copies | 361 | 361 | 571.0 |
| Compute dispatches | 2,199 | 2,199 | 475.7 |
| Image downloads | 302 | 302 | 346.6 |
| Query copies | 443 | 443 | 71.5 |
| Texture uploads | 96 | 96 | 24.6 |

Buffer copies alone do not reach 30 fps in the replay, and the real
gain will be smaller. Compute dispatches and image downloads are the
next largest groups. Each dispatch records its own barrier from all
commands, and each download one from all commands to transfer, so
every one of them waits for all fragment work. The waits substitute
for each other: dispatches alone save 0.6% and downloads alone 1.3%,
because the next buffer copy picks up the same wait.

The downloads do not make the CPU wait. 298 of the 302 finished
after the CPU had already sent a later job, so removing their GPU
wait can shorten the frame. The
[replay output](results/trace/botw-np89-shops-samples/replay.txt) has
the full figures.

### np148

np148 is release np138 plus one opt-in setting, `rp4_frag_scope`
(`debug.eden.frag_scope=1`). The driver is unchanged, so the
pipeline cache stays warm. With the setting off the commands sent
to the driver are the same as on the release.

- Each cached buffer records which byte ranges a fragment job may
  have used in the last three frames. Compute bindings, vertex
  buffers and the uniform and storage buffers of the stages before
  rasterization do not count. Every other use does.
- An upload whose destination has no such use, and whose older
  fragment uses the GPU has finished, records barriers that do not
  ask for the fragment wait. Any other upload waits as before.
- The wait after a render pass is recorded when something first
  needs it. Pass ends that only switch targets or follow a guest
  wait-for-idle no longer ask for it.
- The upload command buffer's closing barrier is skipped when no
  upload used that buffer.

The stage masks it uses with the setting on rely on how PanVK maps
stages to job slots. They are not valid on other drivers.

Still asking for the wait with the setting on: texture uploads,
image downloads, query copies and every compute dispatch.

| Check | Result |
|---|---|
| np148 build | Succeeded. APK SHA-256 `daed10cc65968ded…` |
| [`np148.patch`](eden/experiments/np148.patch) applied to the release sources | Equals the built sources, 16 files |
| [`test_np148.py`](eden/experiments/test_np148.py), the usage record under ASan and UBSan with a randomized model | Passes. The model never skips a wait while a fragment use of the range is unfinished. |
| [`test_replay.py`](tools/atrace/test_replay.py), 8 tests on a hand-built schedule | Pass |
| Device run | Not done |

### np149

np149 is np148 plus the test property `debug.eden.frag_scope_ex`,
which only applies with `rp4_frag_scope` on. Without the property it
sends the same commands as np148.

The scheduler keeps a list of the images written by render passes
that have ended while nothing has waited for their fragment jobs
yet. Recording that wait empties the list. A pass the scheduler
does not track makes every image count as written.

- Bit 1, image downloads. A download waits for fragment work only
  when its source image is on the list.
- Bit 2, compute dispatches. A dispatch waits when it samples an
  image on the list, when it writes an image, or when a fragment job
  may use a buffer range it writes. A range it only reads counts
  when a fragment shader has ever bound a buffer for writing.

My argument for this was that slot 2 jobs run in the order they were
sent and the driver makes the first one after a recorded wait follow
every fragment job sent before it, and that transfers the driver runs
as fragment jobs, such as texture uploads, image copies and clears,
keep their own barriers. A later review found that argument
incomplete: see [the review](#review-of-np149-and-the-np151-fixes-2026-12-14).
np152 replaces np148 to np151. Do not run those four.

An [earlier probe](#kakariko-compute-dispatches-and-the-passes-they-interrupt-2026-12-13)
found 6.3 of 15.4 pass-ending dispatches per frame sampling a target
of the pass they end. Those must still wait, so dispatches will give
back less than the replay bound. `debug.eden.fslog=1` logs how many
downloads and dispatches skip the wait and why the rest do not.

| Check | Result |
|---|---|
| np149 build | Succeeded. APK SHA-256 `4fd245e69b9d39eb…` |
| [`np149.patch`](eden/experiments/np149.patch) applied to the release sources | Equals the built sources, 19 files. It includes np148. |
| [`test_np149.py`](eden/experiments/test_np149.py), the image list under ASan and UBSan against a model of the driver's ordering | Passes. No reader runs before a fragment job that wrote its image. A deliberately broken list fails the test. |
| `test_np148.py` on the np149 sources | Passes |
| Device run | Not done |

Queued for when the device is back, all on np149 with two walks
each: release settings, `rp4_frag_scope`, and `rp4_frag_scope` with
downloads and dispatches, in alternation and repeated. Then
downloads alone, all three with the query copy barriers narrowed,
and `rp4_frag_scope` with the driver treating transfers as free of
fragment work. Each end screenshot needs a check for wrong uniforms
or stale images, the failures these changes could cause.

## Kakariko vertex and tiler time per draw 2026-12-14

Worked out off the device from the saved Kakariko job trace (np89) and
hardware counter captures (np93). Nothing here was measured again on
the device.

**The vertex and tiler slot is the long one.** `tools/atrace/critical.py`
replays the trace like `replay.py` does and follows whatever set each
job's start time back from the end. Run time per frame by slot: vertex
and tiler 26.16 ms in 228.7 jobs, fragment 19.71 ms, slot 2 6.62 ms.
Run time on the critical path, ms per frame
([output](results/trace/botw-np89-shops-samples/critical.txt)):

| Schedule | Total | Vertex and tiler | Fragment | Slot 2 |
|---|---:|---:|---:|---:|
| As traced | 36.16 | 21.50 | 11.03 | 3.62 |
| Buffer and query copies skip fragment waits (np148's best case) | 33.77 | 20.80 | 9.68 | 3.29 |
| Dispatches and downloads as well (np149's best case) | 31.64 | 20.05 | 9.03 | 2.56 |

With no waits between slots at all the frame takes the vertex and
tiler slot's own 26.16 ms.

**Most of that slot's time is a fixed cost per draw.** Hardware
counters for the same walk, per frame: slot 1 active 19.21 M cycles
(22.98 ms at 836 MHz), tiler active 15.37 M (18.38 ms), 4,962 slot 1
jobs for about 4,745 guest draws, 1.316 M triangles. On this GPU the
driver sends one vertex job per draw.
`tools/malicnt/tiler_fit.py` fits tiler active cycles against
triangles and slot 1 jobs over the saved captures
([output](results/counters/tiler-fit.txt)):

| Captures | Samples | Cycles per triangle | Cycles per job | R² |
|---|---:|---:|---:|---:|
| All with busy samples (27) | 2,573 | 3.23 | 2,219 | 0.976 |
| Later PanVK builds only | 2,013 | 3.79 | 2,032 | 0.994 |

The later-build fit predicts 15.07 M tiler cycles per Kakariko frame
against 15.37 M measured: 4.99 M for the triangles and 10.08 M
(12.1 ms) for the jobs. Slot 1 also spent 2.81 M cycles per frame
(3.36 ms, 567 per job) waiting for jobs to finish; whether the tiler
counts as active during that wait is not known. The two BotW captures
are raw files kept off the repo; the other 25 are in
`results/counters/`. Fits of one title or one driver alone are
unstable because triangles and jobs move together, and the fit does
not show what the hardware does with the per-job time.

**The stock driver pays about the same per job.** Whole-capture ratios:

| Capture | Driver | Triangles per job | Tiler cycles per job | Per triangle | Finish wait per job |
|---|---|---:|---:|---:|---:|
| SM3DW 2026-12-06 `prof-sm3dw-stock` | stock | 290 | 2,598 | 8.95 | 757 |
| SM3DW 2026-12-06 `panvk-ubopush-notilerchain` | PanVK | 274 | 2,650 | 9.67 | 890 |
| LA `la-stock-walk` | stock | 496 | 2,550 | 5.14 | 552 |
| LA `la-village-4t` | PanVK | 616 | 4,494 | 7.30 | 899 |
| BotW Kakariko np93 | PanVK | 265 | 3,099 | 11.70 | 567 |

In SM3DW the two drivers are within 2% per job at the same triangles
per job. In LA the stock driver uses more, smaller jobs and less tiler
time per triangle; the captures are not the same walk, so that
difference is not attributed. BotW has not run on the stock driver
since 1.9.0 was installed.

What this means for Kakariko: about 12 ms of each frame's tiler time
follows the number of draws, the stock driver shows the same cost per
job where the comparison is fair, and Eden sends one Vulkan draw per
guest draw. The driver cannot make that part smaller. What is left to
gain is in the waits between slots: 36.16 ms as traced against
26.16 ms with none.

**Waits left after np149's best case** (31.64 ms per frame), each
removed alone on top of it:

| Removed as well | ms/frame | Change |
|---|---:|---:|
| Vertex jobs waiting for image downloads (1.1 per frame) | 30.98 | −2.1% |
| Vertex jobs waiting for compute dispatches | 31.32 | −1.0% |
| Vertex jobs waiting for buffer copies | 31.46 | −0.6% |
| Vertex jobs waiting for texture uploads | 31.55 | −0.3% |
| Every vertex wait on slot 2 (bound) | 29.82 | −5.7% |
| Buffer copies waiting for vertex jobs | 30.89 | −2.4% |
| Every vertex wait on a fragment job (bound) | 30.76 | −2.8% |

A vertex job follows a download because the barrier after the download
makes later work follow slot 2, although a queued download writes only
a buffer the CPU reads. The BotW driver already lets a pass's vertex
job run ahead and holds only its fragment job when the barrier's
second scope has no vertex stage (its 6f rule), but only for a barrier
recorded while a batch is open. Eden records the download's barrier
after the copy's batch has closed, and its second scope is all
commands, so the rule does not apply. Using it for downloads needs
both a narrower second scope in Eden and the driver carrying that
scope over to the next batch. Not built when this was written: the
same driver change would also apply to every other barrier recorded
that way, texture uploads included, and a vertex shader that samples
such a texture would read it too early. It was built later as
[np157 and a trial driver](#np157-and-a-trial-driver-the-vertex-job-does-not-wait-for-a-download),
where the driver keeps the scope only for one exact mask that only
the download barriers use. Copies that wait for vertex jobs
overwrite a buffer range an earlier draw in the same batch of commands
used, so those waits are real.

**Tiler heaps.** A vertex job waits for the fragment job of the pass
that last used its tiler heap; the driver has 16 heaps and 23,041 of
the 24,278 vertex waits on a fragment job in the trace point 16 passes
back. Replayed with
other counts, ms per frame:

| Schedule | 4 | 8 | 16 | 32 | 64 | No wait |
|---|---:|---:|---:|---:|---:|---:|
| As traced | 41.71 | 39.82 | 36.15 | 36.13 | 36.06 | 36.06 |
| np149's best case | 38.41 | 36.04 | 31.64 | 31.39 | 31.21 | 31.21 |

More than 16 heaps would gain at most 1.4% and only after np149.
Not worth a driver build now.

Not usable from this trace: a floor for one job's time. The driver
reads completions in groups, so half of all vertex jobs show no run
time and only sums are meaningful.

**What the image downloads are.** The trace has 2.7 image downloads
per frame. They take 1.62 ms of slot 2 time per frame and sit on the
critical path in every schedule above (1.21 ms in np149's best case).
The CPU does not wait for them, so they are not flushes for a guest
read. In Eden's texture cache that leaves two sources. One is a guest
image-to-buffer copy, which copies the image twice, into the
destination buffer and into a staging buffer for guest memory. The
other is the download Eden queues each time a render target is bound
that the guest has read before or that has a pitch-linear layout,
which happens while reactive flushing is off (the default here and
this profile's setting). The trace does not say which, nor how large
the images are.

np150 is np149 plus a log line for that: with `debug.eden.fslog=1` it
prints every two seconds how many downloads there were by pixel
format, image size, mip level, copy extent and number of destination
buffers (two for the guest copy, one for a queued download). It is
logging only and has not run on the device.
[Patch](eden/experiments/np150.patch); it applies to the np138 release
sources, the patched copy equals the built sources, and
`test_np148.py` and `test_np149.py` pass on them. The build's SHA-256
starts `e29aea55a0e98055`.

Queued for the device with the np150 walks
(`botw-fs-ab4.sh`, local): the np149 matrix, hardware counters during
each walk, the download log, the driver's own count of how each pass
was scheduled (`debug.mesa.panvk.batch.stats=1`), and one Kakariko
walk on the stock driver to compare jobs and tiler cycles per frame in
the same scene.

## Review of np149 and the np151 fixes 2026-12-14

Before running np149 on the device I had a second agent review the
patch against the driver source, without my reasoning for why it was
safe. It reported four ways the changed code could let a job run
before work it depends on. I checked each against the Eden and driver
sources. None has been seen on the device, because none of these
builds has run there.

| # | Affects | What can go wrong | Checked | Fix in np151 |
|---|---|---|---|---|
| 1 | `frag_scope_ex` bit 1 | A guest image-to-buffer copy writes a guest buffer. np149 judged the download by its source image only, so it could overwrite a range a pending fragment job still reads. | Yes: the texture cache passes the guest buffer as a destination. | A download skips the wait only when every destination is a download staging buffer, which no GPU job reads. |
| 2 | bits 1 and 2 | The driver hands a requested wait on fragment work to the next batch, and a batch with a fragment job and no vertex job (a pass that only clears) drops it. np149 emptied its list of pending images when it recorded the wait and relied on the barriers of uploads, copies, blits and clears for images it does not track. After a dropped wait a later download or dispatch could run before the fragment job that wrote its image. | Yes in the driver source: the request reaches the queue only inside the vertex-job branch. Whether BotW produces the sequence is unknown. | The list is emptied only when a download or dispatch that does wait records its own barrier and job, which the driver cannot drop. Any other work outside a pass that may draw into an image makes every image count as pending. Buffer copies, fills and query copies are marked as not doing that. |
| 3 | bits 1 and 2 | A fragment shader that writes a storage image writes an image that is not an attachment, so the list missed it. | Yes: the graphics pipeline binds written image descriptors for the fragment stage. | A draw with such a pipeline makes every image count as pending. |
| 4 | `rp4_frag_scope` itself | np148 left out the barrier at the end of the early-upload command buffer when nothing was uploaded early. That barrier is also what makes the first render pass of a submission follow slot 2 work of the submission before, such as a compute dispatch whose output it reads. | Partly: the release always records it and the driver has a rule for a barrier with no batch after it. I did not trace a guest sequence that needs it. | The barrier is always recorded, with the compute stage as its first scope so it still does not ask for the fragment wait. |

np151 was np150 with these fixes. I then had the same reviewer check
the fixes. It confirmed all four as closed, that no call site is
wrongly marked as not drawing into images, that `rp4_frag_scope`
alone still records the delayed barrier in the same cases, and that
with the setting off the commands equal the release. It found two
narrow leftovers of finding 2:

| Leftover | Fix in np152 |
|---|---|
| A dispatch with a zero group count that waits emptied the list, but the driver makes no job for it, so nothing took the wait. | Only a dispatch that waits and is not empty empties the list. A download that waits no longer does: the driver has paths that make no job for a copy. |
| A deferred clear written out because 32 were already waiting does not come through the usual request, so its image was not marked. | Writing out any deferred clear makes every image count as pending. |

np152 has the ordering rules to test; it replaces np148 to np151.
The build queued for the device is np154 below: np152 with two
download diagnostics (np153) and one more opt-in change. With `rp4_frag_scope` off it records the same commands as the release.
With it on, fewer downloads and dispatches skip the wait than in
np149, so the replay figures above remain upper bounds and the real
gain will be smaller. How much smaller needs the device counters.

| Check | Result |
|---|---|
| np152 build | Succeeded. APK SHA-256 starts `20a7bcf29b30837d` |
| `np152.patch` applied to the release sources | Equals the built sources in the 22 files it touches (see the correction under np153). The three files newly touched since np150 were checked against the committed release patch. The patch is now part of [`np154.patch`](eden/experiments/np154.patch). |
| [`test_np152.py`](eden/experiments/test_np152.py): 2,000 random command streams against a model of the driver with dropped waits, transfers the driver draws, empty dispatches and deferred clears | np152's rules: no reader before a fragment job that wrote its image in 224,845 reads, and 108,128 reads skip the wait. np151's rules on the same streams: 205 reads too early. np149's: 612. |
| `test_np148.py`, `test_np149.py` on the np152 sources | Pass |
| Review of the np152 changes themselves | Done on the np154 sources, see [the third pass](#third-review-pass) |
| Device run | Not done |

Not covered by any test: findings 1, 3 and 4, which are checked by
reading only. The root of finding 2 is in the driver, which should
keep a requested wait when the next batch has no vertex job; that
change is left for the next driver build. Still as before: a guest
image-to-buffer copy always waits, indirect dispatches always wait,
and the stage masks are specific to this PanVK driver.

### np153: np152 with two download diagnostics

The trace has 2.7 image downloads a frame on this road, taking
1.62 ms a frame on the compute slot, and what is downloaded is still
unknown. Eden queues one each time it binds a render target whose
view is marked for it. A view gets the mark when its image is
pitch-linear, or when the guest read the image's memory through a
path Eden can see. With reactive flushing off, as here, Eden does not
see ordinary guest reads, so it keeps downloading in case.

The [replay](results/trace/botw-np89-shops-samples/critical.txt) now
has a schedule with these downloads left out, which shows what is at
stake:

| Schedule, ms per frame | With the downloads | Vertex jobs do not wait for them | Downloads left out |
|---|---|---|---|
| As traced (the release) | 36.16 | 34.79 (−3.8%) | 34.34 (−5.0%) |
| np148's best case | 33.77 | 32.39 (−4.1%) | 31.87 (−5.6%) |
| np149's best case | 31.64 | 30.98 (−2.1%) | 30.91 (−2.3%) |

Like every replay figure these are upper bounds; 30 fps needs
33.33 ms. Most of what the downloads cost is not their own run time
but one wait: the next render pass's vertex job waits for the
download, and the download waits for the fragment job that drew the
image, so the vertex slot stands still until the fragment slot has
caught up. That happens 2.7 times a frame. The middle column keeps
the downloads and removes only that wait, which is safe whether or
not the game needs the pixels: a vertex job does not touch the image
or the staging buffer. Only the fragment job that next draws into the
image has to come after the copy.

Getting the middle column needs a change on each side. This was the
plan; what was built, and how a review changed it, is under
[np157](#np157-and-a-trial-driver-the-vertex-job-does-not-wait-for-a-download)
below.

| Where | Change |
|---|---|
| Eden | The barrier after a download into a staging buffer names only the stages that can write the image next (fragment, compute, transfer), not every stage. |
| PanVK | The driver already lets a vertex job run ahead of such a barrier and holds only the fragment job (its rule 6f), but only when the barrier is recorded while a batch is open. This one is recorded after the copy's batch has closed, so the driver treats its scope as unknown. It has to keep the scope until the next batch opens, and to apply the rule when an older wait on the compute slot is also pending, by giving the vertex job the older wait and the fragment job the newer one. |

The replay assumes work on two slots at once runs at full speed, and
one earlier change that removed slot 2 work,
[writing 42% of buffer uploads from the CPU](#writing-buffer-uploads-from-the-cpu-2026-12-13),
showed no gain outside the spread of walks on the device. The first
device run shows how much of a replay gain is real.

np153 is np152 plus two things, both off unless a property is set:

| Addition | What it tells |
|---|---|
| The download log (`debug.eden.fslog=1`) also prints the image type. Type 3 is pitch-linear. | Which of the two causes marks the images |
| `debug.eden.nodl=1` leaves these downloads out. Diagnostic only: the guest may read stale pixels. | What the downloads cost in total, which bounds any change to them, and from the end screenshot whether the game visibly needs them |

No ordering rule changed from np152.

| Check | Result |
|---|---|
| np153 build | Succeeded. APK SHA-256 starts `eafd494b3f90fe8b` |
| Clean Eden checkout + release patch and the five source files kept beside it + [`np146.patch`](eden/experiments/np146.patch) + `np153.patch` | Equals the built source tree. np153.patch has 23 files and is now part of np154.patch. |
| np153 sources against np152's | Differ only in the four files of the two additions |
| `test_np148.py`, `test_np149.py`, `test_np152.py` on the np153 sources | Pass, with the same figures |
| Device run | Not done |

**Correction to the rows above for np148 to np152.** Those builds, and
np153, also contain the np146 change: the `rp4_all_cores` setting and
the code that asks the power service to keep every core in use. It
was left in the source tree after the LEGO work. The rows saying a
patch "applied to the release sources equals the built sources"
compared only the files that patch touches, with the `rp4_all_cores`
line left out. With the setting off, which is the default and what
every queued run uses, that code checks the setting every five
seconds and does nothing else.

### np154: copy a queued image once

Reading how these downloads are queued showed a case that costs time
for nothing. Eden adds an entry to the queue every time it binds a
marked render target, without checking whether the image is already
queued. When the queue is committed, every entry copies the whole
image, one after the other. An image bound three times since the last
commit is copied three times at the same moment, with the same
pixels, and later written to guest memory three times.

np154 is np153 plus the test property `debug.eden.dlonce=1`, which
keeps the first entry of each image in a commit. Guest memory ends up
the same. With `debug.eden.fslog=1` the log also counts the repeats,
with the property on or off. Nothing changes without the properties.

Whether BotW has such repeats is not known, and the saved trace
suggests few on this road. All 302 download jobs in its 110 frames
stand alone, each sent right after a render pass, with no two in a
row. Repeats in one commit would be sent back to back. They could
still hide inside one job if the driver merges copies that follow
each other, which the trace cannot show. The log counts them on the
first run. If there are none, this switch does nothing here and the
2.7 downloads a frame are 2.7 separate commits.

| Check | Result |
|---|---|
| np154 build | Succeeded. APK SHA-256 starts `9b827cb6a17341b0` |
| Clean Eden checkout + release patch and the five source files kept beside it + np146.patch + `np154.patch` | Equals the built source tree. np154.patch has 24 files and is now part of np157.patch. |
| np154 sources against np153's | Differ only in the texture cache and its one new header |
| [`test_np154.py`](eden/experiments/test_np154.py): the removal against a plain reference on 20,000 random queues under ASan and UBSan, with a model of the cache's commit and write-back | Passes. Guest memory is the same with and without the repeats and the staging offsets still match. |
| `test_np148.py`, `test_np149.py`, `test_np152.py` on the np154 sources | Pass, with the same figures |
| Device run | Not done |

#### Third review pass

The same reviewer read the np154 sources against the driver: the
np152 fixes, which had not been reviewed, and the download changes of
np153 and np154. Nothing was built or run for it.

| Part | Result |
|---|---|
| The two leftovers | Closed |
| New ways for a slot 2 job to run before a fragment job that wrote what it reads, with `frag_scope_ex` 1, 2 or 3 | None found. Every fragment write is either noted by its attachments or makes every image pending, and the one place that empties the list records its own barrier and a real job. |
| All three download properties unset | Same as before: three flags are read once and nothing else runs |
| `debug.eden.dlonce=1` leaves guest memory the same | Could not be broken. Repeats are removed before sizes and offsets are assigned, the kept entry is the last one written back either way, and guest image-to-buffer copies are never touched. |
| Counters added to the commit | Only touched under the texture cache's lock |

It made one finding, about usefulness and not safety: **under np152's
rules the download half of `frag_scope_ex` (bit 1) will almost never
skip a wait.** Every image counts as pending after each presented
frame, each texture upload, copy or blit and each deferred clear, and
only a compute dispatch that waits empties the list. A download also
usually follows the pass that drew its image, which it has to wait
for in any case: in the trace every one of the 302 downloads waits
for a fragment job. So the replay's download share of np149's best
case is mostly not there to be had, and what is left for downloads is
the wait the next vertex job makes on them (above). The log's count
of downloads that skipped the wait will show it. Making more of them
skip safely needs the driver to keep a requested wait when the next
batch has no vertex job, which is the root of review finding 2.

Not checked by the review: how the kernel treats dependencies across
slots, whether an image can be deleted while it still has queued
downloads (unchanged by these builds), and the np146 code.

It also noted something that is in the release driver and not
changed here: when render passes overlap, a pass's vertex job is not
ordered after earlier passes' fragment jobs whatever the barrier
says, so a vertex shader that reads a target the previous pass drew
is unordered. No game in the library has shown a fault from it.

### np157 and a trial driver: the vertex job does not wait for a download

This builds the middle column of the replay table above: the
downloads stay, and the next render pass's vertex job stops waiting
for them. It has two parts, each off unless its property is set.
Nothing here has run on the device.

| Part | Property | What it does |
|---|---|---|
| PanVK: [`6g-scope.patch`](panvk/experiments/6g-scope.patch) on the BotW driver | `debug.mesa.panvk.rp4.cmpfrag2=1` | A barrier after slot 2 work normally loses its second scope unless it is recorded inside a pass, and the vertex job waits. With the property, a barrier whose second scope is exactly the fragment, compute and transfer stages keeps it: between batches, across the end of a command buffer and past a slot 2 batch. The next pass's fragment job takes the wait and its vertex job runs. |
| Eden np157 | `debug.eden.dl_fragdst=1` | The barrier after an image download into a staging buffer uses that mask. No GPU job reads a staging buffer, and only those stages can write the image next. |

The Eden side needed more than the one barrier, because of how Eden
submits work:

| What Eden does | Why the one barrier is not enough | np157 with the property on |
|---|---|---|
| It submits right after committing downloads, and each submission starts with a command buffer for early uploads that always ends with a barrier to every stage | That barrier makes the first vertex job of the next submission wait for the download again | The barrier uses the same mask when the download was the last command of its submission and the new submission has no early uploads |
| After a fence it submits twice in a row, and the second submission has no commands | The narrowed barrier would be spent on the empty submission and the next real one would get the full barrier | A submission with no commands hands the state on unchanged |
| It can commit several downloads at one fence | The second download's barrier for earlier slot 2 work would make the vertex job wait for the first copy | A download recorded right after another one with the narrow barrier does not record that barrier again |
| That barrier is also what orders other slot 2 work of the submission before it, such as a compute dispatch, ahead of the next vertex job | With the mask it no longer does | A download with the narrow barrier first records a barrier from the compute stage to every stage. The driver carries that wait to the next pass's vertex job, which waits for the work before the copy and not for the copy. |
| A vertex, tessellation or geometry shader that writes images runs in the vertex job | It could write the image while it is copied | The first draw with such a shader records one barrier to every stage, and no barrier is narrowed after it |

What can gain is limited to downloads followed directly by a render
pass. [The trace](results/trace/botw-np89-shops-samples/critical.txt)
has 302 downloads in 110 frames:

| Between the download and the next pass | Downloads | The pass's vertex job waits for |
|---|---|---|
| Nothing | 107 | The download itself. These are the ones np157 can free. |
| Only buffer downloads and query copies that Eden records at the same fence, and query copies at the start of the next submission | 112 | The last of those copies, which stands behind the download on slot 2 |
| An early buffer upload of the next submission | 65 | The upload, which stands behind the download in the same way |
| The present | 12 | The present, whose barriers name every stage |
| A texture upload | 6 | The upload |

The second row could be moved. At a fence Eden records image
downloads first, then buffer downloads, then query copies. Recording
the image downloads last would put the other copies ahead of them on
slot 2. The replay puts that at 0.16 ms a frame at most:

| Schedule, ms per frame | Vertex jobs do not wait for downloads | And downloads are recorded last at their fence |
|---|---|---|
| As traced (the release) | 34.79 | 34.64 |
| np148's best case | 32.39 | 32.23 |
| np149's best case | 30.98 | 31.03 |

It gains so little because the next submission usually starts with
another copy, which stands behind the download again. I have not
built it.

#### Review of the trial

A reviewer that had not seen my reasoning read both parts three
times: the first form (np155), the fixes (np156) and the fixes to
those (np157). None of the three builds has run. The third pass found
no ordering problem in np157 and the driver as they are now. The
first pass found two faults, both mine:

| Finding | Effect | Fix |
|---|---|---|
| The driver kept the scope of every barrier without vertex-side stages. Eden records such barriers after texture uploads, image copies and its compute passes, although a vertex shader can read the result. The BotW driver holds the vertex job for them because the scope is lost. | With the driver property alone, a vertex shader could read a texture before its upload finished | The driver keeps the scope only for the one exact mask, which only the download barriers use. Every other barrier is treated as before. |
| np155 narrowed only the barrier after the download. The barrier at the start of the next submission names every stage. | The vertex job would have waited as before. Any measured change would have come from the first finding. | The first and the last two rows of the table above |

The second pass found the first fault closed and no job that could
run too early, and three more things:

| Finding | Effect | Fix |
|---|---|---|
| After a fence Eden submits twice, and np156 spent the narrowed barrier on the empty second submission | The vertex job would still have waited, while Eden's own count would have reported every barrier narrowed | The second row of the table above. Eden's log now counts empty submissions apart, and the driver's count of passes freed after a forced wait is the one to trust. |
| A second download at the same fence recorded its own barrier for earlier slot 2 work | The vertex job would have waited for the first copy | The third row of the table above |
| A framebuffer batch that ends up with no job at all receives the wait and drops it, so the next pass's fragment job is not ordered behind the copy. The BotW driver drops every wait there too; with the narrow barrier this was the one place a wait it names was lost. | Unlikely in Eden, which records no barrier inside a pass | With the property on, such a batch passes its whole wait on |

Two limits stay. Two downloads that end up in separate slot 2 jobs
still leave the vertex job waiting for the first one, because the
driver carries one older wait and not two; by default the driver
merges them into one job. And the narrowing only helps when the next
submission starts with a render pass: a query reset or a slot 2 batch
first takes the wait in a way that holds the vertex job.

The third pass read the np157 fixes and found each sound, with no
job that can run before work it needs. It replayed the streams the
fixes are for on its own model of the driver:

| Stream, after slot 2 work U and a narrowed download D | Vertex job waits for | Fragment job waits for |
|---|---|---|
| One or three empty submissions, then a pass | U | U, D |
| Two downloads in one slot 2 job | U | U, both |
| Two downloads in separate slot 2 jobs | U, the first | U, both |
| The first download's copy made no job | U | U, the second |
| A batch with no job first, older wait present | U, D | U, D |
| A batch with no job first, nothing before D | nothing | D |

It also ran 60,000 random streams through its driver model (no wait
a barrier asks for is missing with the property on) and 11,500
random programs through a model of Eden and the driver together (no
violation; four deliberately broken Eden versions were all caught).
It made three notes, none of them about this change being wrong:

| Note | Kind | What I did |
|---|---|---|
| A batch with no vertex job also drops a pending wait on fragment jobs, so a compute batch after it does not wait for the earlier pass's fragment job unless a new barrier comes first. This is in the release driver and the trial does not change it. | Gap in the release driver | Nothing. Eden normally records its own barrier before each copy or dispatch; the reviewer did not check every path, and neither did I. |
| The narrowed barrier at the start of the next submission is still lost when the buffer or query cache records anything after the download at the fence, and a narrowed barrier does not prove the vertex job ran free (a query reset, compute batch, early upload or present can come first) | Limits what can gain; safe | Nothing. Eden's log counts submissions with commands after their last narrowed download, and the driver's count of passes freed after a forced wait is the real check. |
| Two of the wrong versions of the model were caught by only 11 and 4 jobs in 5,000 random streams | Test could fail falsely if the weights change | Each now has a fixed stream in `test_scope.py` |

The first pass also confirmed that the driver orders jobs as the
BotW driver does when the property is unset, that the fragment job
always ends up behind the slot 2 job when the vertex job's wait is
removed, and that the two flags of the Eden guard are only touched by
the thread that records commands.

The driver rule is checked by a model,
[`test_scope.py`](panvk/experiments/test_scope.py), written from the
patched source (it does not compile the driver). It runs 5,000 random
streams of 40 commands through the BotW driver's rules, the patch and
eleven deliberately wrong versions of the patch:

| Check | BotW driver rules | Patch with the property on |
|---|---|---|
| Waits missing by the barriers' own words | 5,346, all after a batch with no vertex job; 0 on streams without such a batch | 0 |
| Jobs that lose a slot 2 job they followed under the BotW driver's rules, on streams that never use the mask | | 0 |
| Fragment jobs that lose one, on any stream | | 0 |
| Passes whose vertex job ran without the wait | 35 | 4,961 |
| Wrong versions caught | | 11 of 11 |

The first row is a gap in the release driver that the model found:
a batch with no vertex job (a clear with no draws, or a pass that
drew nothing) that receives a wait ends it, and the next pass's
vertex job is not ordered behind the slot 2 work. The patch closes it
when the property is on. The release driver is unchanged, and no game
has shown a fault from it.

| Check | Result |
|---|---|
| BotW driver rebuilt from its patches in a separate tree | Library SHA-256 `c2f16229…`, the same file byte for byte |
| Trial driver build | Succeeded. Library SHA-256 starts `c976117bcbdc44f5`. The patch reverses to the BotW driver's sources. |
| `test_scope.py` | 12 tests pass, with the figures above |
| np157 build | Succeeded. APK SHA-256 starts `26c613e4d5e8b6b1` |
| Clean Eden checkout + release patch and the five source files kept beside it + np146.patch + [`np157.patch`](eden/experiments/np157.patch) | Equals the built source tree. np157.patch has 24 files. |
| np157 sources against np154's | Differ only in six files of the Vulkan renderer: scheduler, graphics pipeline, texture cache and buffer cache |
| `test_np148.py`, `test_np149.py`, `test_np152.py`, `test_np154.py` on the np157 sources | Pass, with the same figures |
| Both switches off | The reviewer found the driver orders jobs as the BotW driver does (also 0 of 120,000 streams differing in its own model) and np156 records the same commands as np154 |
| Third review pass, on the np157 fixes | No ordering problem. With both properties unset nothing changes: 0 of 120,000 streams differ in its driver model, and Eden records the same commands. |
| Device run | Eden's ordering changes: no gain, see [np157 on the device](#np157-on-the-device). The trial driver has not run. |

Not covered by any of this: how the kernel treats the dependencies,
real BotW command streams, and whether a replay gain shows up on the
device at all. The property relies on PanVK doing nothing for an
image layout change; it must not be set on another driver.

The queued device script is `botw-fs-ab9.sh` (local), on np157. It
has 18 runs of two walks each. The runs that decide the most come
first: release settings, uploads only, all three ordering changes,
then the trial driver with its property off (which must match the
release settings) and with both properties on. Then come release
settings with each image copied once and without the downloads, a
second run of the release settings, the trial driver combined with
the upload and dispatch changes, repeats, two splits and the
stock-driver walk. Each run logs how many barriers were narrowed and
how many passes ran their vertex job without the wait.

## Kakariko image read-backs and late delivery 2026-12-14

Eden RP4 np138 (the release), np157 and np158, NCE, 1× handheld,
PanVK `6g-afbc-h16`, the temporary road save on Kakariko's main road.
The GPU clock read 836 MHz in every walk. The thermal guard paused
BotW near 90 °C right after the first walk in most launches, so from
the third group of runs on each launch has one 20-second walk. The
owner's current save was backed up before the first run and restored
and verified after every launch.

### Release clocks, a clock cap and RAM

These are the two walks [queued yesterday](#kakariko-with-all-cores-in-use-and-cpu-clocks-at-the-top-step-2026-12-13).

| Run | Settings | fps | p99 ms | GPU busy |
|---|---|---|---|---|
| [base-b walk 1](results/bench-botw-np138-shops-base-b-r1-081806.json) | Release, hardware clock sampling | 27.24 | 49.99 | 92.0% |
| [base-b walk 2](results/bench-botw-np138-shops-base-b-r2-081842.json) | Same launch | 26.91 | 50.00 | 93.2% |
| [cap-c](results/bench-botw-np138-shops-cap-c-r1-084632.json) | All-cores request and a 2.0 GHz cap request for the large cores | 27.46 | 50.00 | 93.0% |

The hardware clock files read the top step, 2.0, 2.6 and 2.6 GHz,
in every sample of both release walks. Cores were parked in about
40% of those samples. The cap request did not lower the large cores,
which read 2.6 GHz throughout, so cap-c only tests the all-cores
request: no core was parked and the walk measured 27.46 fps. The RAM
controller's status file, readable without root, reported its top
step (4266 Mbps at 750 mV) in every sample of three walks, 70–71
samples each. A run asking for fast RAM did not start because the
cool-down did not reach its start temperature in 28 minutes while
the battery charged; it is no longer needed. Neither the CPU clocks
nor RAM hold this road back.

### np157 on the device

| Run | Settings | fps | p99 ms | GPU busy |
|---|---|---|---|---|
| [off-a](results/bench-botw-np157-shops-off-a-r1-090136.json) | Everything off | 27.14 | 50.00 | 91.0% |
| [off-h](results/bench-botw-np157-shops-off-h-r1-102355.json) | Everything off, a later launch | 28.44 | 66.64 | 93.5% |
| [ex3-c](results/bench-botw-np157-shops-ex3-c-r1-094707.json) | `rp4_frag_scope` and `debug.eden.frag_scope_ex=3` | 27.46 | 50.00 | 91.9% |

The ordering changes of np148–np157 gave no gain larger than the
spread between two launches with everything off. The trial driver
did not run. The bench script built the trial driver's profile from
the profile as it was before the run's options were written, and the
run's own check stopped it with "Missing nondefault
rp4_frag_scope=true". A fixed copy of the script compares the options
it wrote instead. The trial driver still has no device result.

### What BotW reads back each frame

Eden's log in ex3-c counted 21,718 image downloads in 8,665 commits
over 122 seconds, about 6.5 downloads and 2.6 commits a frame. Every
image is pitch-linear:

| Size | Format | Downloads |
|---|---|---|
| 16×3 | RGBA16F | 6,448 |
| 8×1 | RGBA32F | 3,307 |
| 16×1 | RGBA16F | 3,224 |
| 8×8 | RGBA32F | 3,121 |
| 512×512 | RGBA8 | 3,050 |
| Others | | 945 |

The game binds these images as render targets every frame. Reactive
flushing is off on Android, so Eden marks pitch-linear images for
download and queues one at each bind. When the guest then signals a
fence, the queued downloads make the fence real. Eden submits its
commands to the host GPU, and its fence thread waits for that
submission before it writes the pixels into guest memory. np154's
counter found no repeats in 16,823 queued downloads, so copying each
image once has nothing to remove on this road.

| Run | Settings | fps | GPU busy | Picture |
|---|---|---|---|---|
| [ex3nodl-o](results/bench-botw-np157-shops-ex3nodl-o-r1-092630.json) | ex3-c with the downloads off (`debug.eden.nodl=1`) | 30.01 | 87.6% | [No grass, washed-out light](shots/botw-np157-shops-ex3nodl-o-r1-pre.png) |
| [reactgw-s](results/bench-botw-np157-shops-reactgw-s-r1-104036.json) | `use_reactive_flushing` and `rp4_nce_gpuwrites` | 29.98 | 88.1% | [No grass, dark shading on people](shots/botw-np157-shops-reactgw-s-r1-pre.png) |
| nodl-g | Downloads off only | Not measured | | The guard paused the game six seconds into the walk |

Compare the release settings at [the same spot](shots/botw-np157-shops-ex3-c-r1-pre.png).
The game reads these images back, and one of them feeds its grass.
With reactive flushing on under NCE, the walk logged 16 guest faults
and no downloads. NCE handles a guest read of GPU-written memory as a
write and discards the data instead of downloading it. Neither
setting can ship, and their 30 fps comes from frames without grass
rather than from saved waits. The GPU counters over one walk show
where the time went:

| Per frame at 836 MHz | Release settings (np158 log-b, 546 frames) | Reactive flushing (reactgw-s, 600 frames) | Change |
|---|---|---|---|
| GPU active | 32.83 ms | 28.88 ms | −12.0% |
| Vertex and tiler slot | 22.96 ms | 19.33 ms | −15.8% |
| Tiler active | 18.43 ms | 15.60 ms | −15.4% |
| Fragment slot | 17.71 ms | 16.36 ms | −7.6% |
| Compute slot | 4.08 ms | 2.68 ms | −34.3% |
| Vertex and tiler jobs | 5,071 | 4,411 | −13.0% |
| Triangles | 1.379 M | 1.324 M | −4.0% |

About 660 fewer vertex jobs a frame saved 3.6 ms on that slot while
triangles fell 4%. The cost follows the number of draws, not their
size.

### np158: write the read-backs a frame late

np158 is np157 with a per-game option, `rp4_late_dl` (or
`debug.eden.late_dl=1`). When every download queued at a fence is a
pitch-linear image of at most 1 MiB that has been downloaded in each
of at least 30 consecutive frames, the fence stays a stub and nothing
is submitted for it. The copies are recorded as usual. Eden writes
the pixels into guest memory once the host GPU has finished that
submission and every older fence-bound commit has been written.
A pending write is cancelled when the guest writes the memory, the
image is downloaded directly, unmapped or deleted. Downloads queued
for a deleted or unmapped image are dropped; that part also applies
with the option off.

A reviewer that had not seen my reasoning read the patch four times.
The first pass found five problems: pending writes were not cancelled
when memory went away or newer pixels arrived, the rule covered more
images than intended, a late write could land after a newer
fence-bound one, the completion check never refreshed the GPU's
progress, and the rule was evaluated twice per fence. All were fixed.
The second pass asked for queued downloads of deleted images to be
dropped, and the third for the 30-frame streak. The fourth found
nothing that blocks a run.

| Run | Settings | fps | GPU active per frame | GPU busy |
|---|---|---|---|---|
| [late-a](results/bench-botw-np158-shops-late-a-r1-105311.json) | `rp4_late_dl` with download logging | 27.56 | 32.92 ms | 92.2% |
| [log-b](results/bench-botw-np158-shops-log-b-r1-110656.json) | Download logging only | 27.29 | 32.83 ms | 89.2% |
| [late-c](results/bench-botw-np158-shops-late-c-r1-112355.json) | `rp4_late_dl` with download logging | 27.39 | 32.90 ms | 90.6% |
| [off-d](results/bench-botw-np158-shops-off-d-r1-113908.json) | Nothing | 27.34 | 32.97 ms | 92.0% |
| [lateq-e](results/bench-botw-np158-shops-lateq-e-r1-115945.json) | `rp4_late_dl` without logging | 26.69 | 33.67 ms | 91.8% |

In late-a, 12,834 downloaded images in 4,868 commits were written
late and 4,315 images in 1,935 commits kept the fence. late-c had
12,324 in 4,788 late and 4,499 in 1,957 kept. At most 12 late commits
waited at once and nothing was cancelled. The first seconds of each
walk keep every fence while the 30-frame streaks build. The grass
and light match the control ([late-c](shots/botw-np158-shops-late-c-r1-pre.png),
[off-d](shots/botw-np158-shops-off-d-r1-pre.png)).

About three quarters of the downloads no longer forced a submission
and a wait, and the GPU time per frame did not change. The forced
flushes are not what holds this road below 30 fps. The GPU needs
about 32.9 ms of work per frame at its top clock. np158 stays out of
the release.

| Check | Result |
|---|---|
| np158 build | Succeeded. APK SHA-256 starts `6cf4d92978e3d460` |
| [`test_np158.py`](eden/experiments/test_np158.py) | 9 checks pass on the np158 sources; on np157's they give 5 failures and 4 errors |
| [`np158.patch`](eden/experiments/np158.patch) on a clean checkout with the release patch, np146 and np157 | Equals the built sources |
| Release on the handheld afterwards | np138 reinstalled, SHA-256 starts `93d0a4fb9367114a` |

### A second model's reading of the counters

Gemini 4 Neon at extra-high thinking read today's counters and the
Eden and PanVK sources without changing either, and wrote eight
patches, all off by default. They apply cleanly to the current trees.
None has been built, reviewed or run. Its decoder reproduces the
bench script's GPU totals. I checked its main claims against this log:

- In log-b the tiler spends 14.1 M of its 15.4 M active cycles a
  frame (92%) waiting for position shading. The cost of the 5,071
  vertex and tiler jobs a frame is mostly vertex shading on the shader
  cores, not fixed work per job.
- Its strongest lead builds on [vertex shader constants](#kakariko-vertex-shader-constants-2026-12-12)
  and [the np130 tests](#kakariko-vertex-shader-tests-on-np130-2026-12-13).
  Pushing vertex constants into registers cut GPU busy time per frame
  from 33.6 to 30.8 ms (busy share divided by frame rate). The frame
  rate gained 1.3 fps in one launch and 0.1 fps after a relaunch
  because GPU busy fell from 93% to 86%. In an earlier profile, ~30%
  of the driver's uniform work was spent copying uniforms out of
  write-combined memory (see the np7 notes above). The proposal puts
  Eden's uniform stream in CPU-cached memory with one flush per
  submission and lets the driver skip its clean-and-invalidate for
  cached memory the GPU never writes.
- The driver adds a cache-flush job for each of 187 occlusion-query
  passes a frame, before writing their availability. Eden also
  resets one query on the GPU 187 times a frame. Removing either
  might save a few tenths of a millisecond.
- Weaker claims: its combined estimate of 3.8–5.2 ms adds estimates
  that were not measured. The query switches it lists as untested
  were tested on BotW and other games. Relaxing floating-point rules
  could change the picture.

Next on the device: the cached uniform stream, after a review of the
patches that has not seen this reasoning.

## Kakariko with cached uniforms and the Distinct driver 2026-12-14

Eden RP4 np159, NCE, 1× handheld, the temporary road save on Kakariko's
main road, one 20-second walk per launch. The GPU clock read 836 MHz in
every walk. The owner's save was backed up before the first run and
restored and verified after every launch.

### np159: uniforms in CPU-cached memory

np159 is np158 with the uniform ring that Gemini 4 Neon proposed
([its reading](#a-second-models-reading-of-the-counters)). It is off
unless `debug.eden.ubo_cached=1`. When on, Eden copies each uniform
buffer it streams into a 64 MiB ring in CPU-cached, non-coherent memory
instead of the write-combined stream buffer. The Vulkan worker cleans
the written ranges from the CPU cache just before each submission. The
driver half, [wbfast](panvk/README.md#read-cached-uniforms-without-invalidating-them),
lets PanVK read those words with one bulk copy and no invalidation when
the GPU cannot have written that memory. Vertex constant promotion reads
every promoted word on the CPU while a command is recorded, so the
question was whether cheaper reads would speed up the Distinct driver.

Before the review I changed one thing in Neon's patch: Vulkan's memory
allocator could pick PanVK's cached and coherent memory type, which the
driver cleans in full at every submission. np159 asks only for cached
types without coherence. A reviewer that had not seen my reasoning read
both halves and found:

- Cache cleans done on one thread could miss the barrier that completes
  them, because the driver batches that barrier into the next
  submission, which may come from another thread.
  `vkFlushMappedMemoryRanges` now ends with its own barrier.
- After a refused wrap, the ring could reuse a region the GPU was still
  reading. Eden's own stream buffer has the same order. np159 checks the
  first region before it changes any state.
- It asked for counters, timing of the cleans and a fallback when the
  ring cannot be allocated. All three were added.

A second pass found the fixes complete and nothing that blocks a run.
[`test_np159.py`](eden/experiments/test_np159.py) checks the sources and
runs a model of the ring with long GPU stalls. Over 12 seeds it made
733 wraps and 813,955 fallbacks without reusing busy memory or leaving
data uncleaned. The old wrap order reused busy memory 2,895 times.

### np159 and Distinct on the device

The two np158 controls are from [this morning](#np158-write-the-read-backs-a-frame-late).
The Distinct driver is the [np130 test driver](#kakariko-vertex-shader-tests-on-np130-2026-12-13)
that puts vertex shader constants in the fast table, rebuilt byte for
byte.

| Run | Driver and settings | fps | Frames over two refreshes | GPU busy | GPU active per frame |
|---|---|---|---|---|---|
| [off-d, np158](results/bench-botw-np158-shops-off-d-r1-113908.json) | Release driver | 27.34 | 19.6% | 92.0% | 32.97 ms |
| [log-b, np158](results/bench-botw-np158-shops-log-b-r1-110656.json) | Release driver, download logging | 27.29 | 20.1% | 89.2% | 32.83 ms |
| [dist-a](results/bench-botw-np159-shops-dist-a-r1-145207.json) | Distinct | 27.79 | 18.1% | 83.9% | 29.14 ms |
| [dist-h](results/bench-botw-np159-shops-dist-h-r1-165053.json) | Distinct, download logging | 27.79 | 17.6% | 83.3% | 29.38 ms |
| [distlate-f](results/bench-botw-np159-shops-distlate-f-r1-161555.json) | Distinct, download logging and `rp4_late_dl` | 28.06 | 18.1% | 85.0% | 29.19 ms |
| [wbf-d](results/bench-botw-np159-shops-wbf-d-r1-155417.json) | wbfast driver with the cached ring and wbfast on | 27.09 | 23.8% | 81.5% | 29.60 ms |

Four more launches (two with the cached ring, one late-download control
and one release control) did not start: the case stayed above the start
temperature for the 28-minute cool-down limit. The thermal guard paused
the game right after the wbf-d walk (CPU 89.66 °C) and the distlate-f
walk (89.73 °C).
The grass and light matched the release in
[dist-a](shots/botw-np159-shops-dist-a-r1-pre.png),
[distlate-f](shots/botw-np159-shops-distlate-f-r1-pre.png) and
[wbf-d](shots/botw-np159-shops-wbf-d-r1-pre.png). The driver resolved
every promoted word on the CPU and gathered none on the GPU.

| GPU time per frame at 836 MHz | Release (log-b) | Distinct (dist-a) | Change |
|---|---|---|---|
| GPU active | 32.83 ms | 29.14 ms | −11.2% |
| Vertex and tiler slot | 22.96 ms | 17.62 ms | −23.3% |
| Tiler active | 18.43 ms | 13.32 ms | −27.7% |
| Fragment slot | 17.71 ms | 17.84 ms | +0.7% |
| Compute slot | 4.08 ms | 3.67 ms | −10.0% |

The cached ring did its job. Every two seconds Eden wrote about
1.12 GB of uniforms in 1.15 million requests with no fallback, and
cleaned about 1.28 GB in roughly 700 submissions. The cleans took
28–31 ms of Vulkan worker time per two seconds.

| CPU time per frame | off-d | dist-a | dist-h | distlate-f | wbf-d |
|---|---|---|---|---|---|
| Eden GPU thread | 30.5 ms | 31.3 ms | 30.7 ms | 28.0 ms | 27.6 ms |
| Vulkan worker | 17.4 ms | 22.6 ms | 22.8 ms | 21.3 ms | 16.3 ms |
| Three game cores together | 76% of a core | 82% | 79% | 78% | 71% |

These are scheduler run times over each walk divided by its frames.
Distinct moves about 5 ms of work per frame to the Vulkan worker, which
reads the promoted words. The cached ring takes that back and more.

### Late frames with less GPU and CPU work

Distinct took 3.5–3.7 ms of GPU work out of every frame, and the GPU
went from about 92% to 84% busy. The frame rate rose about half a frame
per second: 27.79, 27.79 and 28.06 against 26.91–28.44 for the six
release walks today (27.39 on average). np130 measured
[28.21](#kakariko-vertex-shader-tests-on-np130-2026-12-13) with it.
The cached ring then cut the worker's time per frame by 6.3 ms and the
GPU thread's by about 3.7 ms, and wbf-d was the slowest walk of the day.

In the six walks above, 17.6–23.8% of frames miss the 33.3 ms slot and
last 50 ms. The two runs without grass ([ex3nodl-o and reactgw-s](#what-botw-reads-back-each-frame))
missed 1.5% and 4.3%. Neither the GPU nor any single Eden thread is busy
all the time in the np159 walks, and the misses did not follow the GPU
time or the CPU time that each change removed. A one-walk difference of
0.6 fps is within the spread between launches, so the wbf-d result needs
a repeat before it counts against the ring.

BotW runs at the Low GPU accuracy, where a guest fence never waits for
the host GPU: a fence with downloads only forces a submission and makes
Eden's fence thread wait before it writes the pixels. With `rp4_late_dl`
on Distinct, about one commit per frame still kept its fence during the
walk (18–69 per two seconds), against 20–22 per two seconds standing still.

Neither driver nor the ring goes into the release. Next on the device:
walks with Eden's frame-pipeline trace on the release, Distinct and the
cached ring, to see which thread each late frame waits on.

| Check | Result |
|---|---|
| np159 build | APK SHA-256 starts `84f5342cceef4c38` |
| [`np159.patch`](eden/experiments/np159.patch) | The difference between the np158 sources and the built sources |
| [`test_np159.py`](eden/experiments/test_np159.py) | 8 checks pass on the np159 sources; on np158's, 3 fail and 3 error |
| [wbfast driver](panvk/experiments/6g-wbfast.patch) | Library SHA-256 starts `04856eb9afa10ff4`; the Distinct base rebuilt to its recorded hash `2d8a97b4cbce1310` |
| Logs | No failed GPU job, lost device or unresolved word |

## Kakariko frame-pipeline traces 2026-12-14

Eden RP4 np159 to np161, NCE, 1× handheld, the temporary road save on
Kakariko's main road, one 20-second walk per launch. Eden's
frame-pipeline trace recorded 13 seconds of each walk. The GPU clock
read 836 MHz in every walk. The owner's save was backed up before the
first run and restored and verified after every launch.

### What the GPU thread waits on

In the traced [wbfast walk](results/bench-botw-np159-shops-twbf-b-r1-174322.json)
(27.24 fps), Eden's GPU thread was inside a GPU command for 985 ms of
every second, and the trace showed no wait of its own. Presents came
36.8 ms apart on average. Yet the scheduler counted the thread running
only 75–80% of the time.

An Android scheduler trace of a release-driver walk showed where the
rest went. It ran for 5 seconds; the trace broke the frame capture, so
that walk has no frame rate. The GPU thread ran for 827 ms of every
second and fell asleep 7,353 times, 153 ms per second in all. Eden's
fence thread ended 640 of those sleeps, which took 92 ms per second,
with a median of 0.22 ms and a mean of 0.72 ms. Nothing else came close.
Switch services ended about 8 ms per second of sleep, kernel workers
about 12 ms and the game's CPU cores about 7 ms. After each host fence
the fence thread takes the texture and buffer cache locks and writes
the finished read-backs into guest memory. The GPU thread needs the
same locks for its draws.

### np160: trace spans for fences and the fence thread

np160 is np159 with two more trace spans. One covers every guest fence
wait that makes Eden release its own fences. The other covers the fence
thread's writes into guest memory, split into the part that holds both
cache locks and the query part. np160 also adds
`debug.eden.acquire_nowait=1`, which lets a guest fence wait pass
without signalling an extra host fence at the Low GPU accuracy. A
reviewer confirmed that at Low accuracy releasing fences never waits for
the GPU, so the switch only saves that extra signal.

| Run | Settings | fps | Frames over two refreshes | Fence thread holding both cache locks |
|---|---|---|---|---|
| [toff-a](results/bench-botw-np160-shops-toff-a-r1-184902.json) | Release driver | 27.39 | 19.2% | 67.8 ms per second; p95 1.53 ms, longest 2.95 ms |
| [tnw-b](results/bench-botw-np160-shops-tnw-b-r1-190003.json) | Release driver, `acquire_nowait` | 27.64 | 17.2% | 70.5 ms per second |

No guest fence wait forced a release on the GPU thread in either walk,
so `acquire_nowait` had nothing to skip. The two walks differ by the
spread between launches.

The frames of toff-a by length:

| Frames | Count | Length | GPU thread inside commands | Of that, waiting for a free present image | Fence thread holding the cache locks |
|---|---|---|---|---|---|
| On time (under 40 ms) | 307 | 33.8 ms | 33.4 ms | 0.1 ms | 2.1 ms |
| Late (40–58 ms) | 32 | 44.1 ms | 43.4 ms | 5.5 ms | 3.3 ms |
| Very late (58 ms or more) | 16 | 74.6 ms | 74.4 ms | 35.2 ms | 7.9 ms |

The very late frames spend half their length waiting for an earlier
frame's image to come free, so they are waiting on the GPU or the
display. The late frames are mostly GPU thread work. The fence thread
held both cache locks for 68–70 ms of every second, about 2.5 ms per
frame and longer in late frames. That time goes into reading the
downloaded pixels.

### np161: read-backs in memory the CPU can cache

PanVK on this GPU offers two kinds of memory the CPU can see: coherent
memory that the CPU maps uncached and write-combined, and memory the
CPU caches but that is not coherent. Eden asks for downloads in memory
that is both cached and coherent. No such type exists here, so Vulkan's
allocator falls back to the coherent, uncached type, and every CPU read
of a read-back goes to DRAM.

np161 is np160 plus `debug.eden.dl_cached=1`. With the switch on,
download staging buffers come from the cached type. After the GPU has
finished writing a buffer and before the first CPU read, Eden
invalidates that buffer's lines in the CPU cache. This happens in the
texture cache (eviction, the debug dump, direct downloads, queued and
late read-backs, and the synchronous flush), in the buffer cache (queued
and direct downloads) and in the query cache.

A reviewer that had not seen my reasoning checked:

- every read site and the order of each invalidate against the GPU's
  completion;
- CPU writes into download buffers, threads and buffer lifetimes;
- the fallback when the cached type is missing.

It found one hazard. The driver or the kernel may zero new memory
through a cached mapping. This driver's invalidate cleans each line
before it drops it, so the first invalidate after a download would have
written those zeros over the GPU's pixels. np161 now cleans each new
cached download buffer once, when it is created. A second review found
that fix complete.
[`test_np161.py`](eden/experiments/test_np161.py) checks the read sites
in the source.

| Run | Download memory | fps | Frames over two refreshes | GPU busy | GPU active per frame | Fence thread holding both cache locks |
|---|---|---|---|---|---|---|
| [don-a](results/bench-botw-np161-shops-don-a-r1-193431.json) | Cached | 27.64 | 17.7% | 91.8% | 32.76 ms | 14.2 ms per second |
| [doff-b](results/bench-botw-np161-shops-doff-b-r1-194128.json) | Uncached | 27.51 | 19.4% | 90.9% | 32.65 ms | 68.9 ms per second |
| [don-c](results/bench-botw-np161-shops-don-c-r1-194938.json) | Cached | 27.74 | 18.4% | 93.8% | 32.69 ms | 14.1 ms per second |
| [doff-d](results/bench-botw-np161-shops-doff-d-r1-195812.json) | Uncached | 27.24 | 20.9% | 90.6% | 32.75 ms | 69.5 ms per second |

All four walks ran the release driver. With cached memory the fence
thread's lock holds fell by four fifths. Per on-time frame they went
from 2.2 ms to 0.45 ms. A single hold at the 95th percentile went from
1.55 ms to 0.16 ms, and the longest from 2.9 ms to 0.39 ms. Every two seconds Eden invalidated
about 345 buffers and 84 MiB, which took 2.3 ms in total. The grass and
light matched in [don-c](shots/botw-np161-shops-don-c-r1-pre.png) and
[doff-b](shots/botw-np161-shops-doff-b-r1-pre.png).

| CPU time per frame | don-a | doff-b | don-c | doff-d |
|---|---|---|---|---|
| Eden GPU thread | 30.0 ms | 30.2 ms | 29.8 ms | 29.8 ms |
| Vulkan worker | 17.1 ms | 17.2 ms | 17.1 ms | 17.3 ms |
| Fence thread | 2.0 ms | 3.8 ms | 2.0 ms | 3.9 ms |

The fence thread saved 1.8 ms of CPU time per frame. The GPU thread's
own CPU time did not change. Its waits for a free present image grew
instead: 102–107 ms per second with cached memory, against 36–61 ms
uncached. Without the lock waits, the GPU thread reaches the end of a
frame sooner and then waits for the GPU. On the release driver the GPU
is busy for 32.7 ms of every frame, nearly the whole 33.3 ms slot.

The cached walks averaged 27.69 fps against 27.38 uncached, and missed
18.0% of frames against 20.1%. Both cached walks beat both uncached
walks, but the gap is smaller than the spread between launches: 26.91
to 28.44 for the six release walks earlier today.

### np161 on the Distinct driver

The Distinct driver takes about 3.7 ms of GPU work out of each frame, so
it leaves room for the time np161 gives back. Eight walks alternated the
switch on and off with Distinct. The thermal guard presses Home when the
CPU reads 89.5 °C or more. It stopped three more walks with the switch
on before their 20 seconds were up: two from the usual start at a case
temperature under 34.4 °C and one from a start under 34.0 °C. None of
those three has a frame rate, and each was run again. The last four
walks started with the case under 33.5 °C. The guard paused xon-g, xon-h
and xon-j only after their walks had been recorded.

| Run | Download memory | fps | Frames over two refreshes | GPU busy | GPU active per frame | Fence thread holding both cache locks |
|---|---|---|---|---|---|---|
| [xoff-b](results/bench-botw-np161-shops-xoff-b-r1-201358.json) | Uncached | 27.66 | 20.2% | 82.8% | 29.36 ms | Not traced |
| [xoff-d](results/bench-botw-np161-shops-xoff-d-r1-202900.json) | Uncached | 27.84 | 18.0% | 83.7% | 29.27 ms | 74.1 ms per second |
| [xon-g](results/bench-botw-np161-shops-xon-g-r1-205635.json) | Cached | **29.91** | 6.7% | 90.0% | 29.06 ms | 16.8 ms per second |
| [xoff-f](results/bench-botw-np161-shops-xoff-f-r1-204709.json) | Uncached | 27.84 | 17.7% | 83.7% | 29.28 ms | 76.8 ms per second |
| [xon-h](results/bench-botw-np161-shops-xon-h-r1-210725.json) | Cached | **29.39** | 7.3% | 87.4% | 28.94 ms | 17.4 ms per second |
| [xoff-i](results/bench-botw-np161-shops-xoff-i-r1-211759.json) | Uncached | 27.74 | 19.3% | 81.7% | 29.27 ms | 74.2 ms per second |
| [xon-j](results/bench-botw-np161-shops-xon-j-r1-212837.json) | Cached | **29.93** | 6.0% | 84.8% | 29.01 ms | 16.9 ms per second |
| [xon-k](results/bench-botw-np161-shops-xon-k-r1-213913.json) | Cached | **29.96** | 4.0% | 88.1% | 28.78 ms | 16.3 ms per second |

The trace failed to start in xoff-b. With the switch on, the four walks
averaged 29.80 fps and missed 4.0–7.3% of frames. Without it the four
walks averaged 27.77 fps and missed 17.7–20.2%. Every walk with the
switch beat every walk without it by at least 1.5 fps. In the traced
13 seconds of xon-k, 382 frames were on time and 7 were late, and the
GPU thread spent 20 ms of an on-time frame waiting for the next present
image. That is the 30 fps cap holding it back. The GPU did the same work
per frame either way: 1.37–1.41 million triangles, 17.8–18.2 ms in the
fragment slot and 17.6–18.0 ms in the vertex and tiler slot. The game
did not lower its resolution or detail. The grass and light matched in
[xon-k](shots/botw-np161-shops-xon-k-r1-pre.png) and
[xoff-f](shots/botw-np161-shops-xoff-f-r1-pre.png), and the walks with
the switch end further along the road because the game advances per
frame ([xon-j](shots/botw-np161-shops-xon-j-r1-end.png),
[xoff-f](shots/botw-np161-shops-xoff-f-r1-end.png)).

| CPU time per frame | xoff-d | xoff-f | xoff-i | xon-h | xon-j | xon-k |
|---|---|---|---|---|---|---|
| Eden GPU thread | 31.0 ms | 31.1 ms | 30.9 ms | 28.1 ms | 29.1 ms | 29.7 ms |
| Vulkan worker | 22.6 ms | 22.7 ms | 22.7 ms | 21.3 ms | 22.5 ms | 22.3 ms |
| Fence thread | 3.8 ms | 3.9 ms | 3.8 ms | 1.8 ms | 1.8 ms | 1.8 ms |

xon-g is left out of this table. The guard paused the game 4 seconds
before the second scheduler snapshot, so its run times per frame read
low.

On the release driver the GPU needs 32.7 ms a frame, so it fills the
slot whatever the CPU does. Distinct brings the GPU down to about 29 ms,
but then the GPU thread needs about 31 ms of CPU a frame plus the waits
for the fence thread's locks, which is just over the 33.3 ms slot.
That is why removing GPU work alone (Distinct) or lock time alone (np161
on the release driver) each gained little, and the two together reach
30 fps. Running at 30 fps also means more work every second. The walks
with the switch reached the guard's 89.5 °C sooner than those without
it, and a long session will run warmer than it did at 27.7 fps.

Neither change is in the release yet. Next: the same pair at Impa's
gate and in the forest, then a release build that carries only np161's
change on np138, with BotW's profile on the Distinct driver.

| Check | Result |
|---|---|
| np160 build | APK SHA-256 starts `94ddb42862ab3537` |
| np161 build | APK SHA-256 starts `b1413ba11331e08a` |
| [`np160.patch`](eden/experiments/np160.patch) | The difference between the np159 sources and the built sources |
| [`np161.patch`](eden/experiments/np161.patch) | The difference between the np160 sources and the built sources |
| [`test_np161.py`](eden/experiments/test_np161.py) | 8 checks pass on the np161 sources; on np160's, 2 fail and 6 error |
| Logs | No failed GPU job, lost device or unresolved word in any walk |

## np162: cached read-backs as a release candidate 2026-12-14

### The np162 build

[`np162.patch`](eden/experiments/np162.patch) carries only np161's
change, applied to the np138 release sources without the np159 and
np160 experiments. It adds a per-game setting, `rp4_dl_cached`
(Renderer, off by default). When the setting is on, Eden puts the
buffers that GPU results are copied into for the CPU (download staging)
in memory the CPU can cache. On PanVK that memory is not coherent, so
Eden invalidates a buffer's cache lines before each CPU read, after the
GPU has finished the copy. That covers the texture cache, the buffer
cache and the query cache: eight places in all. A new buffer is
invalidated once when it is created, so no dirty zero-filled lines can
later be written over the GPU's data. If the driver has no cached,
non-coherent memory type, or allocating it fails, Eden uses the old
coherent memory. Eden logs which memory it chose once per game boot,
and with the setting off it behaves exactly as the release does.

The first np162 build was made from v0.2.1 plus the release diff. That
left out the `rp4-tuning` branch's three commits, so the APK had the
official app's package name. Android refused to install it because
the signatures differ, and the official app was not changed (it still
shows its 5 December install). The build was redone from the branch
head. The [eden README](eden/README.md) now says that the release diff
applies to the branch head, not to v0.2.1. The test script now checks
the package name before installing.

A fresh review of the port found nothing blocking. It confirmed that
the per-game setting is loaded before the staging pool is created, that
every download request is covered, and that the patch changes nothing
when the setting is off. It noted three things that were already true
of the release:
- Android keeps one game's per-game settings for the next game launched
  in the same process.
- Download copies end with barriers that do not name host reads (PanVK
  makes the data visible anyway).
- Calling VMA's invalidate from the fence thread relies on the vendored
  VMA 3.3.0 taking no lock.

### np162 at Kakariko

BotW's release profile was used with two changes: the Distinct driver
(`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct.zip`) and
`rp4_dl_cached` on. That combination is labelled "Candidate" below. The
release walk used np162 with the setting off and the release driver.

| Run | Setup | fps | Frames over two refreshes | GPU busy | GPU active per frame | Triangles per frame |
|---|---|---|---|---|---|---|
| [rel-b](results/bench-botw-np162-shops-rel-b-r1-220455.json) | Release driver, setting off | 27.11 | 22.7% | 92.1% | 33.07 ms | 1.39 million |
| [rcon-e](results/bench-botw-np162-shops-rcon-e-r1-221444.json) | Candidate | **29.91** | 4.2% | 84.8% | 28.44 ms | 1.40 million |
| [rcon-h](results/bench-botw-np162-shops-rcon-h-r1-224247.json) | Candidate | **29.96** | 1.5% | 86.0% | 29.06 ms | 1.40 million |

These match np161 on the Distinct driver (29.39–29.96 fps). With the
setting off the log reads `coherent=1 cached-switch=0`, and rel-b
matches the np138 release walks (27.2–27.4). With the setting on, the
log reads `coherent=0 cached-switch=1`. On the road the fence thread
invalidated 355–444 buffers every 2 seconds, about 6 to 7 per frame,
covering 70–140 MB, and spent 2.1–3.9 ms doing it. That is under 2 ms
of CPU per second. The guard paused the game after rcon-e and rcon-h
had been recorded. In rcon-e the CPU peaked at 92.0 °C.

Pictures:
- rel-b: [start](shots/botw-np162-shops-rel-b-r1-pre.png), [end](shots/botw-np162-shops-rel-b-r1-end.png)
- rcon-h: [start](shots/botw-np162-shops-rcon-h-r1-pre.png), [end](shots/botw-np162-shops-rcon-h-r1-end.png)

### np162 in the forest

The forest walk starts from the plateau save, walks the same path every
time and does not turn the camera. The game holds 30 fps there on the
release, so these walks check that the candidate does not make anything
worse. Release and candidate walks alternated.

| Run | Setup | fps | Frames over two refreshes | GPU busy | GPU active per frame | CPU peak |
|---|---|---|---|---|---|---|
| [frel-f](results/bench-botw-np162-forest-frel-f-r1-222500.json) | Release | 29.98 | 0.3% | 86.1% | 29.24 ms | 83.8 °C |
| [fcon-g](results/bench-botw-np162-forest-fcon-g-r1-223333.json) | Candidate | 29.98 | 0.8% | 87.5% | 27.77 ms | 86.9 °C |
| [fcon-i](results/bench-botw-np162-forest-fcon-i-r1-225230.json) | Candidate | 29.98 | 4.3% | 81.8% | 25.73 ms | 79.5 °C |
| [frel-j](results/bench-botw-np162-forest-frel-j-r1-230101.json) | Release | 29.98 | 8.2% | 88.8% | 29.13 ms | 79.4 °C |
| [fcon-k](results/bench-botw-np162-forest-fcon-k-r1-230958.json) | Candidate | 30.01 | 1.0% | 85.1% | 27.07 ms | 82.1 °C |
| [frel-l](results/bench-botw-np162-forest-frel-l-r1-231830.json) | Release | 30.01 | 0.8% | 90.4% | 29.11 ms | 80.4 °C |
| [fcon-m](results/bench-botw-np162-forest-fcon-m-r1-232643.json) | Candidate | 29.98 | 1.0% | 78.9% | 25.92 ms | 82.2 °C |

Every walk held 30 fps. A frame over two refreshes here is almost
always one 50 ms frame followed by a 16.7 ms one, so the average stays
at 30. How often that happens depends on the launch more than on the
build: the worst walk was a release walk (frel-j, 49 such frames) and
the candidate walks had 5–26. In the 13 seconds of Eden's trace, 0–3
guest frames came more than 40 ms apart in the release walks and 3–7
in the candidate walks. That is far fewer than the displayed frames
show, so most of the uneven display comes from where Eden's frames
land relative to the display's refresh, not from late frames. The
candidate used 1.4–3.5 ms less GPU time per frame for the same 0.85
million triangles, and the forest looked the same
([frel-l](shots/botw-np162-forest-frel-l-r1-pre.png),
[fcon-m](shots/botw-np162-forest-fcon-m-r1-pre.png)).

| Check | Result |
|---|---|
| np162 build | APK SHA-256 starts `dde358cfdad45c24`, package `dev.eden.eden_emulator.rp4` |
| [`np162.patch`](eden/experiments/np162.patch) | The difference between the np138 release sources and the built sources |
| [`test_np162.py`](eden/experiments/test_np162.py) | 8 checks pass on the np162 sources; on the release sources, 2 fail and 6 error |
| Driver | The Distinct driver's `IDVS distinct stage mode 1` line appears in every candidate walk and in no release walk |
| Logs | No failed GPU job, lost device or unresolved word in any walk |

### np162 as the release

np162 became the release at 23:33. The RP4 app is now np162, APK
SHA-256 `dde358cfdad45c24`. The Distinct zip is in `gpu_drivers/`, and
[BotW's profile](configs/per-game-rp4/01007EF00011E000.ini) selects it
and turns `rp4_dl_cached` on. The new profile is the old one with
those four lines changed or added. The official app still shows its
5 December install. These three walks used the profile exactly as
released, with no test settings.

| Run | Place | fps | Frames over two refreshes | GPU busy | GPU active per frame | CPU peak |
|---|---|---|---|---|---|---|
| [krel-a](results/bench-botw-np162-shops-krel-a-r1-233612.json) | Kakariko road | **29.78** | 3.0% | 89.5% | 29.29 ms | 87.3 °C |
| [frel-b](results/bench-botw-np162-forest-frel-b-r1-234532.json) | Forest | **29.98** | 1.8% | 80.3% | 26.43 ms | 79.2 °C |
| [krel-c](results/bench-botw-np162-shops-krel-c-r1-235354.json) | Kakariko road | **29.91** | 3.2% | 91.4% | 28.89 ms | 89.0 °C |

Each walk logged the Distinct driver and `coherent=0 cached-switch=1`.
The guard paused the game 10 seconds after each road walk had been
recorded, at 89.9 and 90.4 °C. In the 13 traced seconds of the road
walks, 9 and 12 of about 388 guest frames came more than 40 ms apart.
The fence thread spent 2.6–2.8 ms every 2 seconds on average invalidating
download buffers. Pictures:
[krel-c start](shots/botw-np162-shops-krel-c-r1-pre.png),
[krel-c end](shots/botw-np162-shops-krel-c-r1-end.png),
[frel-b start](shots/botw-np162-forest-frel-b-r1-pre.png).

Run the release checks with `bench-fs10.sh` and `bench-pl10.sh`, which
expect the Distinct driver in the profile. The release diff in
[`eden/rp4-tuning.diff`](eden/rp4-tuning.diff) now includes np162. Applied
to the `rp4-tuning` branch head, it gives the same tree as the old diff
followed by [`np162.patch`](eden/experiments/np162.patch). The helper
[`rp4_invalidate_download.h`](eden/rp4_invalidate_download.h) is copied
in like the other new files.

### np162 at Impa's gate

The village save loads facing Impa's gate. With no camera turn, Link
walks back and forth in front of it. This is the view that measured
[26.40 fps on np74](#botw-in-kakariko-village-2026-12-12). Two walks
on the released profile, from separate launches:

| Run | fps | Frames over two refreshes | GPU busy | GPU active per frame | Triangles per frame | CPU peak |
|---|---|---|---|---|---|---|
| [grel-a](results/bench-botw-np162-gate-grel-a-r1-000259.json) | **29.98** | 3.5% | 90.4% | 28.64 ms | 1.20 million | 80.6 °C |
| [grel-b](results/bench-botw-np162-gate-grel-b-r1-001113.json) | **29.98** | 2.3% | 85.0% | 28.32 ms | 1.21 million | 79.9 °C |

The longest frame in either walk was 50 ms, and the guard did not
pause either one. In the traced 13 seconds, 12 and 2 of 389 guest
frames came more than 40 ms apart. The village, villagers and HUD
look as before ([grel-b end](shots/botw-np162-gate-grel-b-r1-end.png)).
BotW now holds its 30 fps target at all three places measured: the
main road (29.78 and 29.91), Impa's gate (29.98 and 29.98) and the
forest (29.98). The gate walks use `bench-gt10.sh`, which is
`bench-fs10.sh` without the camera turns.

## Link's Awakening on np162 2026-12-15

Link's Awakening ran on the np162 release with its saved profile:
PanVK `6g-afbc-sc10-h16`, NCE, 1× handheld and automatic pacing. Each
launch loaded a verified copy of the Mabe Village autosave and made
two 30-second walks with the stick pattern from
[`run_la_bench.sh`](harness/run_la_bench.sh). Two other setups
alternated with the release:
- Distinct: BotW's driver, with LA's cache skip mask of 10 set by
  property.
- Cached read-backs: np162's `rp4_dl_cached` on.

| Launch | Setup | Walks in fps | GPU busy |
|---|---|---|---|
| rrel-a | Release | [58.95](results/bench-la-np162-rrel-a-r1-001932.json) / [59.42](results/bench-la-np162-rrel-a-r2-002005.json) | 86.7% / 90.5% |
| dst-b | Distinct | [59.45](results/bench-la-np162-dst-b-r1-003041.json) / [59.12](results/bench-la-np162-dst-b-r2-003114.json) | 88.5% / 85.8% |
| rel-c | Release | [59.79](results/bench-la-np162-rel-c-r1-004023.json) / [59.59](results/bench-la-np162-rel-c-r2-004056.json) | 91.2% / 88.4% |
| dst-d | Distinct | [59.79](results/bench-la-np162-dst-d-r1-005028.json) / [59.99](results/bench-la-np162-dst-d-r2-005102.json) | 91.3% / 90.5% |
| rel-e | Release | [59.89](results/bench-la-np162-rel-e-r1-010010.json) / [59.62](results/bench-la-np162-rel-e-r2-010042.json) | 89.9% / 89.1% |
| dlc-f | Cached read-backs | [59.55](results/bench-la-np162-dlc-f-r1-010939.json) / [59.69](results/bench-la-np162-dlc-f-r2-011012.json) | 90.5% / 91.5% |

| Setup | Pooled fps | Frames | At one refresh | Frames of two refreshes or more | P99 ms | Longest ms |
|---|---|---|---|---|---|---|
| Release | **59.54** | 10,720 | 99.21% | 85 | 16.70 | 49.98 |
| Distinct | 59.59 | 7,152 | 99.29% | 51 | 16.69 | 49.99 |
| Cached read-backs | 59.62 | 3,578 | 99.39% | 22 | 16.69 | 49.99 |

On np62 the same walk measured 59.07 fps with 98.4% of frames at one
refresh. The three setups are within the spread between launches.

Mali counters over 20 seconds of each second walk show why. The GPU
was active about 15.0 ms of each 16.7 ms frame, and fragment work used
12.4–12.6 ms of each shader core's time. Vertex shading used 2.5–2.6 ms
on the release driver and 2.2–2.3 ms on Distinct. The vertex and tiler
slot needed only 3.9–4.5 ms. Distinct cuts vertex shader time as it
did in BotW, but in Link's Awakening the fragment slot sets the pace,
so total GPU time did not change. The shader cores issue arithmetic in
about 22% of their active cycles. Each frame shades about 28 million
fragment threads across many full-screen passes, including the
tilt-shift blur. Neither trial is kept.

The first launch screen-recorded a third walk:
`tools/flashcount.py` found **0 flashes in 1,469 frames**, and
`tools/magenta.py` found 0 frames with magenta or blue blocks. That
walk measured [58.69 fps](results/bench-la-np162-rrel-a-r3-002038.json)
while recording. The recording stays local. The village, tilt-shift
blur and water look right ([rel-e end](shots/la-np162-rel-e-r2-end.png),
[recorded walk end](shots/la-np162-rrel-a-r3-end.png)). Every launch
restored the original save and profile and verified their hashes.

## LEGO Horizon with the all-cores request from Eden 2026-12-15

np163 is the np162 release plus the [np146 patch](eden/experiments/np146.patch)
unchanged. That patch adds the per-game setting `Cpu.rp4_all_cores`.
While a game with the setting runs and is not paused, Eden asks
MediaTek's power service to keep every core in use. The request
holds for 20 seconds and is renewed every 5 seconds. Eden releases it
on pause and when the activity closes. The service accepted the
request from inside the app: each launch with the setting logged
`cpu-active: holding all cores`, and no sample found a parked core.
The APK SHA-256 starts `fb240a5dfe20423d` and the package is
`dev.eden.eden_emulator.rp4`.

Each launch used a copy of the prologue save, the saved LEGO profile
(NCE, PanVK `5m`, automatic pacing) and the same 20-second walk. The
script sampled `sched_isolated` four times a second during the walk.
The first launch without the setting stopped during its checks right
after the APK install, before it changed anything. The other five ran
in alternating order.

| Run | `rp4_all_cores` | fps | Frames over two refreshes | GPU busy | Peak CPU °C | Samples with a core parked |
|---|---|---|---|---|---|---|
| [acr-b](results/bench-lego-np163-acr-b-022403.json) | On | 28.71 | 10.6% | 82.0% | 80.8 | 0 of 80 |
| [off-c](results/bench-lego-np163-off-c-023608.json) | Off | 28.46 | 12.8% | 81.0% | 80.8 | 11 of 80 |
| [acr-d](results/bench-lego-np163-acr-d-024749.json) | On | 28.34 | 11.8% | 83.1% | 84.2 | 0 of 80 |
| [off-e](results/bench-lego-np163-off-e-025918.json) | Off | 28.71 | 9.4% | 83.2% | 80.4 | 11 of 80 |
| [acr-f](results/bench-lego-np163-acr-f-031022.json) | On | 28.61 | 11.3% | 81.6% | 78.2 | 0 of 80 |

With the request the walks averaged 28.55 fps, and without it 28.59.
The kernel parked a core in 14% of the samples without the request.
On 12-13 it had parked one in 17–52% of samples, and the slowest walks
then were the ones with the most parking. On the saved profile,
parking was light in this session, and keeping the cores in use
changed nothing. The request is not adopted. LEGO stays at about
28.5 fps with the GPU 81–83% busy, so the limit is still on the CPU
side. The next suspect is how quickly Eden's GPU thread gets a core
after it wakes ([socket polling and wake delays](#lego-horizon-socket-polling-and-wake-delays-2026-12-13)).

## Paper Mario castle courtyard on np162 2026-12-15

The castle approach that gave Paper Mario's earlier 29.88 fps is not
gameplay. Its 20-second window [starts on a black loading
screen](shots/pm-np162-rel-b-castle-r1-pre.png) and ends at the
[arrival dialogue](shots/pm-np162-rel-b-castle-r1-end.png). The load
stalls for 233–350 ms, so the average falls short of 30. On np162 the
approach measured 29.24–29.49 fps in six launches (29.39 pooled, longest
frame 350 ms). Held dialogue measured 29.98–30.01. The first window of
each launch measured 60 fps with the GPU 7% busy. It recorded a menu
screen and is excluded.

The game becomes playable right after that dialogue. Three launches
went on with spaced A presses (2.5 seconds apart). The HUD appeared
[by the 16th press](shots/pm-np162-x-a-x16.png), with Mario in control
in the castle courtyard. The script then walked Mario up, right, down
and left for 20 seconds while timing. All launches used the saved
profile (stock Mali with `pin-4`, NCE, automatic pacing, 1× handheld)
and a copy of the save, and restored the save and profile afterwards.

| Launch | Courtyard walk fps | Longest frame ms | Frames over 100 ms |
|---|---|---|---|
| [x-a](results/bench-pm-np162-x-a-walk-021049.json) | 29.88 | 133.28 | 2 |
| [x-b](results/bench-pm-np162-x-b-walk-032535.json) | 30.03 | 66.65 | 0 |
| [x-c](results/bench-pm-np162-x-c-walk-034240.json) | 29.96 | 66.64 | 0 |

Pooled over 1,800 frames the walk averaged **29.96 fps** with p99 50 ms.
86.5% of frames lasted exactly two refreshes (33.3 ms). Most of the rest
came in 16.7/50 ms pairs, which keep the 30 fps average. The two stalls
over 100 ms came in the first launch, which pressed A 36 times before
the walk instead of 24. Mario and Luigi moved and drew correctly
([x-b start](shots/pm-np162-x-b-walk-pre.png),
[x-b end](shots/pm-np162-x-b-walk-end.png)). The GPU was 69–75% busy.
Paper Mario meets its 30 fps target in gameplay. The loading stall
before the castle is the remaining blemish.

## LEGO Horizon on the Distinct driver 2026-12-15

LEGO had stayed at about 28.5 fps on PanVK `5m`. The 6g drivers
[cost it about 1.5 fps on 12-11](#lego-horizon-adventures-2026-12-10-night).
The faster AFBC build [blew out its bloom](#same-recipe-on-lego-horizon-2026-12-12).
The Distinct build that BotW now uses had not been tried on it. That
build is `6g-afbc-h16` plus the separate stage modes, Reuse, Group and
Distinct patches ([PanVK](panvk/README.md)). It promotes vertex and
fragment constants by default.

All launches ran the np162 release (`dde358cfdad45c24`). Each used a
copy of the prologue save and the saved LEGO profile (NCE, automatic
pacing, 1× handheld), and walked the same 20-second route. The
saved profile and save were restored and verified after every launch.

### Distinct driver and cached read-backs

"Distinct" sets the profile's driver to
`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct.zip`. "Cached
read-backs" turns on np162's `rp4_dl_cached`, which helps BotW. The
three settings ran in turn across two batches. The second batch also
captured the driver's log. Each of those Distinct launches logged
`rp4: IDVS distinct stage mode 1`.

| Run | Setting | fps | Frames at one / two / three refreshes | p99 ms | Longest ms | GPU busy | Peak CPU °C | Samples with a core parked |
|---|---|---|---|---|---|---|---|---|
| [off-a](results/bench-lego-np162-off-a-035515.json) | Saved (`5m`) | 28.49 | 17 / 478 / 73 | 49.99 | 83.31 | 81.4% | 79.3 | 12 of 80 |
| [dst-b](results/bench-lego-np162-dst-b-040632.json) | Distinct | 31.08 | 61 / 544 / 16 | 49.98 | 66.65 | 85.4% | 82.4 | 9 of 80 |
| [dlc-c](results/bench-lego-np162-dlc-c-041813.json) | Cached read-backs | 26.86 | 9 / 396 / 131 | 50.00 | 66.65 | 74.7% | 79.2 | 48 of 80 |
| [dst-d](results/bench-lego-np162-dst-d-042918.json) | Distinct | 30.23 | 68 / 489 / 40 | 66.64 | 99.97 | 84.5% | 78.8 | 41 of 80 |
| [off-e](results/bench-lego-np162-off-e-044010.json) | Saved (`5m`) | 28.56 | 13 / 489 / 69 | 49.99 | 66.65 | 82.5% | 76.5 | 11 of 80 |
| [dlc-f](results/bench-lego-np162-dlc-f-045051.json) | Cached read-backs | 26.89 | 12 / 400 / 118 | 66.65 | 99.97 | 76.6% | 78.2 | 53 of 80 |
| [dst-g](results/bench-lego-np162-dst-g-050125.json) | Distinct | 31.61 | 79 / 540 / 13 | 49.98 | 66.64 | 85.9% | 82.6 | 9 of 80 |
| [off-h](results/bench-lego-np162-off-h-051253.json) | Saved (`5m`) | 26.31 | 10 / 367 / 144 | 66.65 | 83.32 | 75.1% | 76.4 | 57 of 80 |
| [dst-i](results/bench-lego-np162-dst-i-052335.json) | Distinct | 30.81 | 67 / 515 / 35 | 49.99 | 50.00 | 83.2% | 78.5 | 38 of 80 |
| [off-j](results/bench-lego-np162-off-j-053428.json) | Saved (`5m`) | 27.09 | 15 / 402 / 121 | 50.01 | 99.98 | 81.2% | 78.2 | 44 of 80 |
| [dst-k](results/bench-lego-np162-dst-k-054509.json) | Distinct | 31.63 | 72 / 554 / 7 | 49.97 | 50.00 | 86.1% | 86.1 | 7 of 80 |

The rows are in test order. Frame counts use 25 ms and 41.7 ms
as the bounds between one, two and three refreshes. The 5 Distinct
walks averaged **31.07 fps**. Across 3,110 frames, 85.0% took two
refreshes, 3.6% took three, and 0.3% took longer. The four
saved-profile walks averaged 27.61 fps. Across 2,211 frames, 18.4%
took three refreshes. No walk had a frame over 100 ms. The average is
above 30 because the game sometimes delivers frames one refresh apart.
On the saved driver that happens less often.

The kernel's parking of cores 6 and 7 still costs speed. The saved
walks with 44 and 57 parked samples measured 27.09 and 26.31. The
Distinct walks with 38 and 41 measured 30.81 and 30.23, still above
30. Cached read-backs made LEGO slower: 26.86 and 26.89 fps, with a
core parked in 48 and 53 of 80 samples. It logged one 1 MiB read-back
buffer, invalidated in 0.02 ms per 2 seconds, so LEGO has little
read-back work for it to speed up. It stays off for LEGO.

The pictures match the saved driver. The walk's start and end
([dst-k start](shots/lego-np162-dst-k-pre.png),
[dst-k end](shots/lego-np162-dst-k-end.png),
[saved driver end](shots/lego-np162-off-a-end.png)) show the snow,
lanterns and light shafts with no bloom blow-out. The mean brightness
of the start view was 58.0–61.3 on Distinct and 56.8–58.3 on `5m`.
Near-white pixels were 0.10–0.12% on Distinct and 0.09–0.11% on `5m`.
The [12-12 blow-out](shots/lego-np46-both-a-end.png) was 21.6% near
white. Which of Distinct's four patches gives the gain is not isolated.

### LEGO release check on the Distinct profile

LEGO's profile now uses the Distinct driver
([profile](configs/per-game-rp4/010073C01AF34000.ini)); nothing else
in it changed. Two launches on the saved profile afterwards:

| Run | fps | Frames at one / two / three refreshes | p99 ms | Longest ms | GPU busy | Peak CPU °C | Samples with a core parked |
|---|---|---|---|---|---|---|---|
| [rel-l](results/bench-lego-np162-rel-l-055640.json) | 30.36 | 53 / 517 / 37 | 49.99 | 66.65 | 84.6% | 78.9 | 38 of 80 |
| [rel-m](results/bench-lego-np162-rel-m-060745.json) | 31.16 | 61 / 548 / 15 | 49.98 | 50.00 | 85.4% | 82.8 | 7 of 80 |

Pooled they measured **30.76 fps**, with 4.2% of frames at three
refreshes. Both logged `rp4: IDVS distinct stage mode 1`
([rel-m end](shots/lego-np162-rel-m-end.png)). LEGO Horizon meets its
30 fps target in the prologue. The tested scene is the prologue only.
Later areas and co-op are untested.

## Metroid Prime Remastered on the Frigate (2026-12-15)

Metroid Prime Remastered was the final title below its 60 fps target
(first-person walking was already locked at 59.97 fps, while Morph Ball
rolling on the Frigate Orpheon landing pad ran ~53 fps on `6i`). Testing
moved to a new Normal game in slot 2 on the Frigate Orpheon landing pad
using [bench_mpr_pad.sh](harness/bench_mpr_pad.sh) (three 20-second Morph
Ball rolls plus a 20-second first-person check, with temporary copies of
the save and shader cache so the owner's Tallon IV slot-1 save stayed
untouched and verified byte-for-byte).

### Baselines and 64-counter Mali-G77 diagnosis

On `np162`, the saved `6i` driver averaged **52.92 fps** across three
rolls (`51.98 / 54.07 / 52.72`, 1% low 20.01 fps, p99 49.98 ms, GPU
81.0%), and the `Distinct` driver averaged **55.24 fps** (`55.27 /
55.02 / 55.42`, 1% low 30.00 fps, p99 33.34 ms, GPU 79.2%).

Decoding all 64 Mali-G77 hardware counters on `Distinct` (`malicnt`,
200 ms periods at 836 MHz) showed that the entire Morph Ball slowdown was
on **Job Slot 2 (compute)**, not fragment or vertex shading:

- `GPU_ACTIVE`: **14.82 ms/frame** (Morph Ball) vs **10.23 ms/frame**
  (first person), +4.59 ms/frame.
- `JS0_ACTIVE` (fragment): **5.61 ms/frame** (Morph Ball) vs **6.69 ms/frame**
  (first person).
- `JS2_ACTIVE` (compute): **7.67 ms/frame** (`178.5 jobs/f`, `108.5 tasks/f`)
  vs **1.09 ms/frame** in first person — a **+6.58 ms/frame (+604%)** spike.
- Summing extra per-core `COMP_ACT` across `SC0..SC8` gave `7.20 core-ms/f`
  against `7.67 wall-clock ms/f` (**0.94 effective cores out of 9**).

Two PanVK v9 JM bugs caused every 1D/2D compute job (`v9_prerast_vs`,
`v9_prerast_gs`, `panlib_xfb_gs_count`, `panlib_xfb_gs_emit`, and game
`vkCmdDispatch` with `Z == 1`) to run as a single hardware task on one
shader core:

1. All three Valhall v9 JM `COMPUTE_JOB` packing sites hardcoded
   `task_axis = MALI_TASK_AXIS_Z, task_increment = 1`.
2. `kbase_kmod.c` extracted `max_tasks_per_core` from `RAW_THREAD_FEATURES >> 24`
   (the CSF bit offset), while Mali-G77 JM reports `thread_features = 0x00048000`
   (`max_task_queue = 4` in bits `[23:16]`, `max_registers = 32768` in bits
   `[15:0]`), misdecoding `max_tasks_per_core = 1`.

[6g-v9-taskaxis-gsdirect.patch](panvk/experiments/6g-v9-taskaxis-gsdirect.patch)
fixes `kbase_kmod.c` to prefer kernel-decoded `KBASE_GPUPROP_MAX_TASK_QUEUE`
and `KBASE_GPUPROP_MAX_REGISTERS` (with JM/CSF-aware fallbacks), ports CSF's
`calculate_task_axis_and_increment()` to direct Valhall v9 JM compute jobs
(keeping indirect jobs and `PANLIB_XFB_GS_COUNT_SCAN` at `(Z, 1)`), adds a
`JM_BARRIER` (`rp4_wls_bar`) when `PANVK_RP4_CMP_MERGE` merges two
shared-memory (`wls_size > 0`) compute dispatches without an intervening
pipeline barrier (caught during independent pre-device review), and skips
the redundant `panlib_fill_scalar` / indirect-patch jobs for direct
non-empty GS draws (`PANVK_RP4_GS_DIRECT`).

### Diagnostic counter A/B (`Distinct` vs `distinct-ta1`, with counters + profiler)

| Run | Mode | fps | 1% low | p99 ms | GPU load | `GPU_ACTIVE` | `JS2_ACTIVE` | `JS2_TASKS/f` | `alloc-stalls` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `mpr-diag-distinct-1` | Morph Ball | 54.32 | 30.00 | 33.35 | 80.8% | 14.82 ms/f | 7.67 ms/f | 108.5 | 312–471/s |
| `mpr-diag-ta1-1` (`TASK_AXIS=2`) | Morph Ball | **59.97** | **59.93** | **16.69** | **57.8%** | **9.47 ms/f** | **1.70 ms/f** | **1,354.9** | **7–79/s** |
| `mpr-diag-distinct-1` | First Person | 59.97 | 59.91 | 16.69 | 65.0% | 10.23 ms/f | 1.09 ms/f | 58.6 | — |
| `mpr-diag-ta1-1` (`TASK_AXIS=2`) | First Person | **59.97** | **59.91** | **16.69** | **44.3%** | **6.73 ms/f** | **0.54 ms/f** | **274.7** | — |

Spreading compute workgroups across all 9 cores cut `JS2_ACTIVE` by
**-5.97 ms/frame (-77.8%, 4.5×)** and total `GPU_ACTIVE` by
**-5.35 ms/frame (-36.1%)**, while eliminating the `JS1_WAIT_ISSUE` stall
(`0.95 -> 0.04 ms/f`) and cutting kbase `alloc-stalls` ~15×.

### Full 3-roll Frigate benchmark and promoted `distinct-ta` release check

| Build / Driver | `ball1` | `ball2` | `ball3` | **Ball Avg** | **Ball 1% Low** | **Ball p99** | **Ball GPU** | First Person |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `6i` (old saved profile, [run](results/bench-mpr-np162-6i-a-ball1-085154.json)) | 51.98 | 54.07 | 52.72 | **52.92** | 20.01 | 49.98 ms | 81.0% | 59.97 (GPU 47.8%) |
| `Distinct` (baseline) | 55.27 | 55.02 | 55.42 | **55.24** | 30.00 | 33.34 ms | 79.2% | — |
| `distinct-ta1` (`TASK_AXIS=1 + GS_DIRECT=1`, [ball1](results/bench-mpr-np162-ta1-gsd-full-ball1-103033.json) / [ball2](results/bench-mpr-np162-ta1-gsd-full-ball2-103110.json) / [ball3](results/bench-mpr-np162-ta1-gsd-full-ball3-103148.json) / [fp](results/bench-mpr-np162-ta1-gsd-full-fp-103223.json)) | 59.82 | 59.92 | 59.77 | **59.84** | 59.91 | 16.69 ms | 57.4% | 59.72 (GPU 69.4%, facing barrier) |
| **`distinct-ta` (default-on release, zero debug props**, [ball1](results/bench-mpr-np162-distinct-ta-rel-ball1-104212.json) / [ball2](results/bench-mpr-np162-distinct-ta-rel-ball2-104251.json) / [ball3](results/bench-mpr-np162-distinct-ta-rel-ball3-104328.json)) | **59.97** | **59.97** | **59.97** | **59.97** | **59.93** | **16.69 ms** | **58.8%** | — |

On the promoted default-on profile ([010012101468C000.ini](configs/per-game-rp4/010012101468C000.ini),
`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta.zip`, zero `debug.*`
properties), all three 20-second Morph Ball rolls delivered **1,200 of 1,200
frames** (`59.97 fps`, 1% low `59.92–59.94 fps`, p99 `16.68–16.69 ms`).
Visual inspection confirmed intact Morph Ball glow, cyan ribbon trail,
translucent blue/orange energy barriers, lighting, visor HUD, and Morph Ball
bomb detonations with zero GPU faults
([ball1](shots/mpr-np162-distinct-ta-rel-ball1-end.png),
[ball3](shots/mpr-np162-distinct-ta-rel-ball3-end.png),
[fp](shots/mpr-np162-ta1-gsd-full-fp-end.png),
[bomb](shots/mpr-np162-ta1-gsd-full-bomb-1.png)).
All 172 other device files and the owner's Tallon IV save verified
byte-for-byte unchanged. Metroid Prime Remastered now meets its 60 fps
target in both first person and Morph Ball (**36 of 36 games passing**).

## BotW p99 30 fps: lockless present, VSync PLL and PanVK p99a (2026-12-17)

On the released `np162` + `Distinct` setup, BotW averaged ~29.8–30.0 fps
at 720p (1× handheld, NCE, v1.9.0) across Kakariko Road, Impa's Gate and
the Great Plateau Forest, yet `ft_ms_p99` sat at **49.99 ms** (20.0 fps
1% low) with `50.0 / 16.7 ms` frame pairs every ~10 frames.

### Root-cause trace diagnosis (`np162` + `Distinct` vs `distinct-ta`)

`edentrace` + SurfaceFlinger (`tools/edentrace/display.py`) + 64-counter
Mali-G77 captures (`tools/malicnt/decode.py`) + 1 ms `gtl` timelines on
Kakariko's main road (exact `0.37 s` final camera turn matching `krel-c`)
isolated three separate causes:

1. **Lock contention in `Swapchain::Present`:** On `np162` + `Distinct`
   ([diag](results/bench-botw-p99-base-road1-diag-201343.json), 29.98 fps,
   p99 49.99 ms), guest `QueueBuffer` ran at 30.01 fps (0 frames > 42 ms),
   yet SurfaceFlinger received 64 `50.0 ms` frames. Every single 3-refresh
   frame had `QueuePresent call_ms` averaging **9.01 ms** (max **15.08 ms**)
   versus **0.42 ms** on normal frames, because `Swapchain::Present`
   locked `scheduler.submit_mutex` behind `VulkanWorker::Submit`
   (221 ms/s, max 19.27 ms in `kbase_atom_alloc` with 354 alloc-stalls/s),
   even though BotW uses `rp4_fence_only=true` (`waitSemaphoreCount == 0`,
   where PanVK's `QueueSignalReleaseImageANDROID` immediately returns
   `fd = -1` without touching the queue).
2. **Open-loop present pacing drift:** `Rp4PresentDeadline` paced to
   `33.333333 ms` from a random initial phase, drifting ~0.33 ms/s against
   the RP4 Pro panel's actual `2 × 16.661254 ms = 33.322508 ms` refresh
   period across SurfaceFlinger's latch cutoff (`actual - request ∈ [16.2, 32.7] ms`).
3. **Multi-core compute headroom (`distinct-ta`):** Switching BotW from
   `Distinct` to `6g-afbc-h16-distinct-ta`
   ([r1](results/bench-botw-p99-ta-road1-r1-202207.json): 29.83 fps, p99
   49.99 ms, GPU 87.5%) cut `JS2_ACTIVE` to **2.87 ms/f**, `GPU_ACTIVE` to
   **28.49 ms/f** (~4.8 ms/f idle headroom at 836 MHz), kbase alloc-stalls
   9× (354 → 40/s), and `Submit` 4× (207 → 53 ms/s).

### Wave 1: Eden RP4 `np164` + PanVK `6g-afbc-h16-distinct-ta-p99a`

- **Eden RP4 `np164`** adds: (E1) lockless `Swapchain::Present` on
  Android PanVK when `render_semaphore == VK_NULL_HANDLE` (default on;
  `debug.eden.present_nolock=0` restores the lock), (E2) a closed-loop
  VSync PLL (`Renderer.rp4_vsync_pll`, default off) using
  `VK_GOOGLE_display_timing` to measure the real panel period `T` (1/16
  EMA) and hold present-to-display latency centered in the latch window
  (`26.5 ms` target), and (E3) `Renderer.rp4_ubo_cached` (default off,
  `np159` port). Verified offline with 33 ASan/UBSan tests (0 missed
  refreshes across 2.4M simulated frames with ±8 ms jitter).
- **PanVK `6g-afbc-h16-distinct-ta-p99a`** adds proactive kbase event
  harvesting (`kbase_kmod_rp4_harvest` + batch wait on stall,
  `PANVK_RP4_KBASE_DRAIN=16`), 64-bit serial-tagged atom handles
  eliminating recycled-slot ABA races (22/22 ASan/TSan tests pass;
  offline bench cut `JOB_SUBMIT`s 20,707 → 3,319 and stalls 19,873 →
  2,485), `PANVK_RP4_CMP_MERGE` 64 → 256, and direct WB UBO reads
  (`PANVK_RP4_WBFAST=1` + `util_post_flush_fence()`).

### Device results across Kakariko Road, Impa's Gate and Great Plateau Forest

All runs use 1× handheld 720p, NCE, v1.9.0, verified benchmark save copies
(owner save restored and SHA-256 verified after every launch), and zero
`debug.*` properties on clean walks (`r1`, `r2`):

| Scene & Setup | Walk | fps | p50 ms | p99 ms | 1% low | max ms | GPU load | Peak CPU °C | Shots |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Kakariko Road — `np162` + `Distinct` | [r1](results/bench-botw-p99-base-road1-r1-201319.json) | 29.74 | 33.32 | 49.99 | 20.00 | 50.00 | 91.2% | 89.2 | [pre](shots/botw-p99-base-road1-r1-pre.png) / [end](shots/botw-p99-base-road1-r1-end.png) |
| Kakariko Road — `np162` + `distinct-ta` | [r1](results/bench-botw-p99-ta-road1-r1-202207.json) | 29.83 | 33.32 | 49.99 | 20.00 | 50.00 | 87.5% | 91.0 | [pre](shots/botw-p99-ta-road1-r1-pre.png) / [end](shots/botw-p99-ta-road1-r1-end.png) |
| Kakariko Road — `np164` + `p99a` (`rp4_vsync_pll` + **`rp4_ubo_cached=true`**) | [r1](results/bench-botw-np164-p99a-road-a-r1-205258.json) / [r2](results/bench-botw-np164-p99a-road-a-r2-205322.json) | 28.94 / 28.71 | 33.32 | 49.99 / 49.99 | 20.00 / 20.00 | 50.00 | 85.5% / 86.1% | 91.8 | [pre](shots/botw-np164-p99a-road-a-r1-pre.png) / [end](shots/botw-np164-p99a-road-a-r1-end.png) |
| **Kakariko Road — `np164` + `p99a` (`rp4_vsync_pll=true`, `rp4_ubo_cached=false`)** | [r1](results/bench-botw-np164-p99a-road-noubo-r1-210610.json) | **29.93** | 33.32 | **33.41** | **29.94** | 50.00 | **85.5%** | 89.9 | [pre](shots/botw-np164-p99a-road-noubo-r1-pre.png) / [end](shots/botw-np164-p99a-road-noubo-r1-end.png) |
| Kakariko Road — `np164` + `p99a` (`rp4_vsync_pll=true`, `rp4_ubo_cached=false`) | [r2](results/bench-botw-np164-p99a-road-noubo-r2-210634.json) | 29.91 | 33.32 | 49.97 | 20.01 | 50.00 | 87.1% | 92.3 | — |
| **Impa's Gate — `np164` + `p99a` (`rp4_vsync_pll=true`, `rp4_ubo_cached=false`)** | [r1](results/bench-botw-np164-p99a-gate-a-r1-212343.json) / [r2](results/bench-botw-np164-p99a-gate-a-r2-212407.json) | **29.98 / 29.93** | 33.32 | **33.41 / 33.37** | **29.93 / 29.97** | 49.98 / 66.64 | 87.6% / 90.9% | 84.5 | [pre](shots/botw-np164-p99a-gate-a-r1-pre.png) / [end](shots/botw-np164-p99a-gate-a-r1-end.png) |
| **Great Plateau Forest — `np164` + `p99a` (`rp4_vsync_pll=true`, `rp4_ubo_cached=false`)** | [r1](results/bench-botw-np164-p99a-forest-a-r1-211555.json) / [r2](results/bench-botw-np164-p99a-forest-a-r2-211619.json) | **29.98 / 30.01** | 33.32 | **33.37 / 33.34** | **29.97 / 29.99** | 50.00 / **33.46** | 84.0% / 79.4% | 82.3 | [pre](shots/botw-np164-p99a-forest-a-r1-pre.png) / [end](shots/botw-np164-p99a-forest-a-r1-end.png) |

Key findings from Wave 1:
- **Lockless present eliminated the `QueuePresent` stall completely:** in
  `botw-np164-p99a-road-noubo-diag`, `QueuePresent` dropped from `34.9 ms/s`
  (p95 `9.56 ms`, max `15.08 ms`, 3v mean `9.01 ms`) to **`9.5 ms/s`
  (mean `0.32 ms`, p99 `0.53 ms`, max `1.10 ms`)**.
- **VSync PLL locked tightly:** tracked real panel `T = 16,660.7–16,661.5 µs`
  within ±25 µs (`lat = 26,435–26,450 µs`), delivering **0 missed refreshes
  in 20 seconds** on Great Plateau Forest `r2` (`ft_ms_max = 33.46 ms`,
  `p99 = 33.34 ms`), **p99 33.37–33.41 ms** on both Impa's Gate walks, and
  **p99 33.41 ms** (`735/742 = 99.06%` on-time, only 5 three-refresh
  frames) on Kakariko Road `r1`.
- **`rp4_ubo_cached=true` regressed BotW's `GPU` thread by +4.1 ms/frame**
  (26.5 → 30.6 ms/f; 29.93 → 28.94 fps) despite cutting `VulkanWorker` by
  3.4 ms/f (20.8 → 17.4 ms/f): streaming 590 MB/s of write-only UBO data
  into WB cached memory pollutes Cortex-A78 L2/L3 cache with write-allocate
  lines. It stays **off** for BotW.
- **Remaining gap on hot Kakariko Road `r2`:** `r2` held `730/742`
  (98.38%) frames on time with only 9 three-refresh frames (2–3 frames over
  the 1% cutoff as CPU temp reached 92.3 °C). `gtl` and `edentrace` confirm
  hardware GPU stays at `28.5 ms/f` (85.5% busy), while **Eden's `GPU`
  thread is saturated at `30.5 ms/f` (`91.6%` of a big core, `983 ms/s`)**
  alongside `VulkanWorker` (`22.9 ms/f`, `68.9%`). Wave 2 (`np165` + PanVK
  `p99b`) targets Eden's `GPU` thread and `VulkanWorker` CPU load directly
  so Kakariko Road holds `p99 <= 33.4 ms` even under sustained heat.

## BotW p99 30 fps locked across all scenes and 60 s Kakariko soak (2026-12-18)

Three follow-up waves eliminated CPU saturation, SurfaceFlinger early latches,
self-inflicted PLL slips, and redundant L2 cache cleans, locking BotW (v1.9.0,
720p 1× handheld, NCE) to **30.01 fps with `p99 = 33.34–33.35 ms` (`29.99 fps`
1% low)** across Great Plateau Forest, Impa's Gate, canonical 20 s Kakariko
Road walks, and a **continuous 60-second Kakariko Road thermal soak** with
**zero `debug.*` properties**.

### Wave 2: PanVK `6g-afbc-h16-distinct-ta-p99b` + Eden RP4 `np165`

- **PanVK `distinct-ta-p99b`** (`panvk/experiments/6g-p99b.patch`, 21/21
  ASan/UBSan/TSan tests pass) adds: (P3) adaptive UBO copy-cache bypass
  (`< 32 hits / 2,048` → bypass for `32,768` lookups, eliminating wasted
  hashing on BotW's 0%-hit streamed uniforms), inline NEON `rp4_wc_copy16`,
  thread-local batched UBO stats, and a 4-entry per-thread generation-validated
  BO VA MRU cache (`304 → 6.9 ns`); (P4) per-command-buffer content-based
  descriptor deduplication (blend, depth/stencil, driver sets, resource tables,
  push sets) plus a full-key blend descriptor cache.
  - On BotW Kakariko Road (`np164` + `p99b`), `VulkanWorker` CPU dropped **−31%**
    (`22.9 → 15.7 ms/f`), Eden's `GPU` thread dropped **−25%**
    (`30.5 → 22.9 ms/f`) by relieving Cortex-A78 cluster/L3 contention, and peak
    CPU temperature fell by **−10.4 °C**. Tuning the PLL target to `29.5 ms`
    (`botw-np164-p99b-pll295-road`) delivered back-to-back **`29.98 / 29.98 fps`,
    `p99 = 33.35 / 33.34 ms`** on both walks.
- **Eden RP4 `np165`** (`eden/experiments/np165.patch`, 8/8 ASan/UBSan/TSan
  suites pass, 13/13 mutants caught) optimizes Eden's `GPU` thread: (E4) 4×`u64`
  `DirtyState` + packed `u16` dirty tables + inline `ProcessDirtyRegisters` /
  `DmaPusher::CallMethod` + incrementing DMA batch; (E5) pre-decoded Maxwell
  macros on local stack + flat 4096-entry `MacroEngine` cache + `std::visit`;
  (E6) fast scalar pre-checks in `GraphicsPipelineCacheKey::operator==` and
  `FastTag`/`last_transition` in `Next()`; (E7) split `Scheduler` condition
  variables (`worker_cv`/`drain_cv`, ~80% fewer wakeups); (E8a) default-on
  intra-draw UBO stream dedup (`debug.eden.ubo_intradraw=1`); and (E8b) opt-in
  cross-draw `rp4_ubo_reuse` (default off).
  - With `rp4_ubo_reuse=false`, `np165` + `p99b` achieved a **0-miss Kakariko
    Road walk** ([r1](results/bench-botw-np165-p99b-road-a-r1-222053.json):
    `30.01 fps`, `p99 = 33.34 ms`, `max = 33.37 ms`, `601/601` frames on 2v).
  - **Negative trial — `rp4_ubo_reuse=true` (E8b):** regressed Kakariko Road to
    **`28.39 / 28.31 fps`** (`p99 49.99 ms`, 85–88 three-refresh frames per
    20 s, [r1](results/bench-botw-np165-p99b-road-reuse-r1-223412.json) /
    [r2](results/bench-botw-np165-p99b-road-reuse-r2-223436.json)) because
    snapshot `memcmp` runs on the `GPU` thread. Stays **off**.

### Wave 3: `desiredPresentTime` (`np166`), burst-immune PLL (`np167`), and smart `SKIP_CACHE_END` (`PanVK p99c`)

Hardware timestamps on Android 13 SurfaceFlinger (`SF duration = 15.67 ms`,
`SF phase = 1.00 ms`, `HWC tolerance = 4.0 ms`) and 60-second Kakariko thermal
soaks uncovered three subtle pacing and thermal bottlenecks:

1. **`VkPresentTimeGOOGLE::desiredPresentTime = V_k - T/4` + backward rebase
   (`np166`, `eden/experiments/np166.patch`):**
   - Setting `desiredPresentTime = V_k` (`0.00 ms` below `V_k`) straddled
     SurfaceFlinger's upper hold cliff and ping-ponged 76 frame pairs per 20 s
     ([v1-r1](results/bench-botw-np166-p99b-road-v1-r1-231042.json)).
   - Targeting **`V_k - T/4`** (`4.17 ms` clear of `V_k`, `12.50 ms` past
     `V_{k-1}`, `cutoff = V_{k-1}`, `DEFAULT_TARGET_US = 29'500`, guarded by
     `CLOCK_MONOTONIC`) gives >100× PLL jitter margin (`±15–35 µs` locked
     error), while **backward rebase** (`s.next = ready - off; pending_paced = s.locked && !rebase;`)
     eliminates 4-refresh (`66.65 ms`) recovery stalls (28/28 ASan/UBSan tests,
     235,548 unit checks). Delivered **0-miss walks on all three scenes** with
     `p99b` (Kakariko Road [diag1-r1](results/bench-botw-np166-p99b-road-diag1-r1-235148.json)
     `30.01 fps, max 33.44 ms`; Impa's Gate [r2](results/bench-botw-np166-p99b-gate-rel1-r2-235856.json)
     `30.01 fps, max 33.40 ms`; Great Plateau Forest [r2](results/bench-botw-np166-p99b-forest-rel1-r2-001331.json)
     `30.01 fps, max 33.54 ms`).
2. **Burst-immune VSync PLL slip threshold (`np167`, `eden/experiments/np167.patch`):**
   - On a 60-second Kakariko Road soak, `np166`'s `SLIP_LATE_FRAMES = 2` at
     `10.5 ms` injected **12 self-inflicted `49.98 ms` slips** after isolated
     1–2 frame spikes had already recovered, keeping 60 s soak `p99` at
     `49.98 ms` ([soak60](results/bench-botw-np166-p99b-road-rel-b-soak60-234442.json),
     `29.85 fps`, peak CPU `99.5 °C`).
   - `np167` raises the slip detector to **`4 of 8` late frames at `11.5 ms`**
     (`SLIP_LATE_FRAMES = 4`, `SLIP_MARGIN_US = 18'000`), cutting self-inflicted
     slips to **0/0** across all 7 burst models in offline simulation (vs
     3,078–5,942 in `np166`; 32/32 `test_np167` + 33/33 `test_np164` + 8/8
     `test_np165` + 8/8 `test_np162` pass under ASan/UBSan/TSan) and **0 slips**
     during a live 60 s Kakariko soak.
3. **Safe submit-scoped `BASE_JD_REQ_SKIP_CACHE_END` (`PanVK distinct-ta-p99c` r2,
   `panvk/experiments/6g-p99c.patch`):**
   - On `p99b`, `CACHE_FLUSH = 619/frame` and `JS0_WAIT_FLUSH = 1.27 ms/frame`
     drove 60 s soak CPU temperatures to `99.5 °C`. Unconditional `sc10`
     (`skipcache=10`) previously produced striping after sleep and missed frames
     in soak.
   - `p99c` implements **`PANVK_RP4_SMART_SKIPCACHE=1`** (`debug.mesa.panvk.rp4.skipcache_smart`)
     plus serial-safe completed-join skipping (`PANVK_RP4_JOIN_SKIP=1`):
     strictly interior `FS`/`T` atoms skip their redundant end-of-atom L2 clean
     — including in-pass occlusion-query batches where `rp4_frag_avail()`
     already emits `MALI_JOB_TYPE_CACHE_FLUSH(clean_shader_core_ls, l2_clean)`
     before `WRITE_VALUE_JOB(avail=1)` and deferred `rp4_nreset` batches — while
     always retaining full END cleans on final submit atoms, `oq_open`, `rp4_qw`
     (fixing a pre-existing vertex-chain XFB/pipeline-stats coherence hole),
     timestamps, `after_frag`, `set_event`, pre-`wait_events` availability
     batches, and resubmits. Verified across 2,322,432 decision-table
     combinations and an adversarial L2 eviction + TSan concurrent-poll
     simulator (35/35 offline tests pass, **0 stale reads**, 10/10 negative
     controls caught).
   - On live BotW Kakariko Road (`prof=1`), `p99c` r2 skips **93%** of FS/T
     END cleans (**`8,866 / 9,525` atoms**, up from 16% before OQ relaxation)
     and drops 60 s soak peak CPU temp from **99.5 °C → 91.5 °C (−8 °C)**.

### Final zero-prop release verification (`Eden RP4 np167` + `PanVK 6g-afbc-h16-distinct-ta-p99c`)

All BotW runs use 1× handheld 720p, NCE, v1.9.0, `rp4_vsync_pll=true`,
`rp4_ubo_cached=false`, `rp4_ubo_reuse=false`, verified benchmark save copies
(owner's live save restored and SHA-256 verified byte-for-byte after every
launch), and **zero `debug.*` properties**:

| Scene & Setup | Run | Dur | fps | p50 ms | p99 ms | 1% low | max ms | 2v on-time | GPU load | Peak CPU °C | Shots |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Kakariko Road — `np165` + `p99b` (`rp4_ubo_reuse=false`) | [r1](results/bench-botw-np165-p99b-road-a-r1-222053.json) | 20 s | **30.01** | 33.32 | **33.34** | **29.99** | **33.37** | **601/601 (100%)** | 87.0% | 87.2 | [pre](shots/botw-np165-p99b-road-a-r1-pre.png) / [end](shots/botw-np165-p99b-road-a-r1-end.png) |
| Kakariko Road — `np165` + `p99b` (**`rp4_ubo_reuse=true` trial**) | [r1](results/bench-botw-np165-p99b-road-reuse-r1-223412.json) / [r2](results/bench-botw-np165-p99b-road-reuse-r2-223436.json) | 20 s | 28.39 / 28.31 | 33.32 | 49.99 / 49.99 | 20.00 / 20.00 | 50.00 | 81.5% / 81.0% | 83.1% | 92.9 | — |
| Kakariko Road — `np166` + `p99b` (soak comparison, 12 slips) | [soak60](results/bench-botw-np166-p99b-road-rel-b-soak60-234442.json) | 60 s | 29.85 | 33.32 | 49.98 | 20.01 | 50.02 | 1745/1792 (97.4%) | 87.1% | 99.5 | — |
| **Kakariko Road — `np167` + `p99c` (canonical 20 s)** | [rel1-r1](results/bench-botw-np167-p99c2-road-rel1-r1-014300.json) / [rel4-r1](results/bench-botw-np167-p99c2-road-rel4-r1-020637.json) | 20 s | **30.01 / 30.01** | 33.32 | **33.34 / 33.35** | **29.99 / 29.98** | 49.99 / 49.98 | **99.0% / 99.7%** | **86.3% / 86.0%** | 88.6 / 92.9 | [pre](shots/botw-np167-p99c2-road-rel1-r1-pre.png) / [end](shots/botw-np167-p99c2-road-rel1-r1-end.png) |
| **Kakariko Road — `np167` + `p99c` (60 s continuous soak)** | [soak60](results/bench-botw-np167-p99c2-road-rel1-soak60-014407.json) | **60 s** | **30.01** | **33.32** | **33.34** | **29.99** | 50.03 | **1795/1801 (99.67%)** | **86.0%** | **91.5** | [pre](shots/botw-np167-p99c2-road-rel1-soak60-pre.png) / [end](shots/botw-np167-p99c2-road-rel1-soak60-end.png) |
| **Impa's Gate — `np167` + `p99c`** | [r1](results/bench-botw-np167-p99c2-gate-rel1-r1-021219.json) / [r2](results/bench-botw-np167-p99c2-gate-rel1-r2-021243.json) | 20 s | **30.01 / 29.98** | 33.32 | **33.35 / 33.35** | **29.99 / 29.98** | **33.39** / 49.98 | **100% / 99.2%** | **83.7% / 85.0%** | **83.7 / 85.1** | [pre](shots/botw-np167-p99c2-gate-rel1-r1-pre.png) / [end](shots/botw-np167-p99c2-gate-rel1-r1-end.png) |
| **Great Plateau Forest — `np167` + `p99c`** | [r1](results/bench-botw-np167-p99c2-forest-rel1-r1-021804.json) / [r2](results/bench-botw-np167-p99c2-forest-rel1-r2-021827.json) | 20 s | **30.01 / 30.01** | 33.32 | **33.34 / 33.34** | **29.99 / 29.99** | 50.00 / 49.98 | **99.3% / 99.7%** | **85.8% / 83.8%** | **83.8 / 85.8** | [pre](shots/botw-np167-p99c2-forest-rel1-r1-pre.png) / [end](shots/botw-np167-p99c2-forest-rel1-r1-end.png) |
| **Cross-game check — Link's Awakening (`np167`, untouched LA profile)** | [r1](results/bench-la-np167-check-r1-022128.json) | 30 s | **59.79** | 16.66 | **16.69** | **59.93** | **33.34** | **1787/1794 (99.61% 1v)** | 91.0% | **74.0** | [spawn](shots/la-np167-check-r1-spawn.png) / [end](shots/la-np167-check-r1-end.png) |

Visual inspection across every scene confirmed spotless rendering: intact grass,
campfire flames, shops, banners, frog statues, NPCs (Pikango), foliage, dynamic
shadows, HUD, and zero GPU faults or `SKIP_CACHE_END` artifacts; Link's
Awakening in Mabe Village likewise showed zero flashes or regressions and rose
from 59.54 (`np162`) to **59.79 fps** (`99.61%` on 1v, `max = 33.34 ms`).
Promoted `Eden RP4 np167` + `PanVK 6g-afbc-h16-distinct-ta-p99c` +
`rp4_vsync_pll=true` into BotW's live profile
([01007EF00011E000.ini](configs/per-game-rp4/01007EF00011E000.ini)) on
2026-12-18 while leaving all other 35 profiles untouched.


## BotW thermal steady-state p90 30 fps on np168b and p99e (2026-12-19)

The 2026-12-18 release held 30 fps in short and 60-second runs, but a one-hour
real playthrough on the promoted `np167` profile (PanVK `distinct-ta-p99c`)
showed that it did not stay there once the handheld was fully heat-soaked:

| 1-hour playthrough | fps | p50 ms | p90 ms | p95 ms | p99 ms | ≤ 2v | AP °C |
|---|---:|---:|---:|---:|---:|---:|---:|
| All 3,600.5 s (99,791 frames, 0 gaps) | 27.72 | 33.32 | 49.98 | 49.99 | 66.64 | 83.91% | 58.0 avg |
| Q1 (minutes 0–15) | 29.76 | 33.32 | **33.33** | **33.34** | 49.98 | 97.72% | 49.5 |
| Q2 (minutes 15–30) | 28.33 | 33.32 | 49.98 | 49.98 | 50.00 | 87.55% | 59.1 |
| Q3 (minutes 30–45) | 26.29 | 33.33 | 49.99 | 49.99 | 66.65 | 73.15% | 61.4 |
| Q4 (minutes 45–60) | 26.50 | 33.32 | 49.98 | 49.99 | 66.65 | 75.19% | 61.8 |

That recording read the big core's clock from `scaling_cur_freq`, which showed
2,600 MHz in every sample of the hour. The fixed-scene hot benchmark below reads
MediaTek's `/proc/cpufreq/MT_CPU_DVFS_B/cpufreq_freq` instead, and there the
thermal policy (`PPM_POLICY_THERMAL` active in 100% of samples) pulls `cpu7`
down to **484–659 MHz** at times. PanVK's default `0xf0` pin keeps Eden's
`GPU`, `VulkanWorker` and fence threads on the four A78s, so when `cpu7` drops,
those threads wait on it.

### Method

Every run below is a 120-second Tier 1 capture on Kakariko Road (BotW v1.9.0,
720p 1× handheld, NCE, `rp4_vsync_pll=true`) after pre-heating the handheld to
an AP temperature of at least 59.5 °C, the Q3–Q4 steady state of the hour. The
cadence columns count frames by refresh: `≤ 2v` is frames shorter than 42 ms.
`B` is the average `MT_CPU_DVFS_B` clock in MHz, with its minimum.

| Run | Setup | fps | p50 | p90 | p95 | p99 | max ms | ≤ 2v | 3v / 4v+ | B MHz avg (min) | AP °C avg / max |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [baseline](results/bench-botw-hot-baseline-np167-p99c-120s-201442.json) | `np167` + `p99c` promoted, zero props | 25.59 | 33.33 | 49.99 | 49.99 | 66.65 | 83.31 | 66.05% | 966 / 73 | 1,686 (659) | 60.0 / 60.4 |
| [bigcore70](results/bench-botw-hot-probe-bigcore70-120s-202619.json) | as baseline, test prop `debug.mesa.panvk.bigcore=70` | 27.42 | 33.32 | 49.98 | 49.99 | 49.99 | 83.30 | 80.44% | 623 / 18 | 2,482 (659) | 60.4 / 60.8 |
| [bigcore0](results/bench-botw-hot-probe-bigcore0-120s-204052.json) | as baseline, test prop `debug.mesa.panvk.bigcore=0` (no pinning) | 27.65 | 33.32 | 49.98 | 49.99 | 50.00 | 50.08 | 80.50% | 644 / 0 | 2,551 (1,937) | 60.1 / 60.6 |
| [p99d](results/bench-botw-hot-np167-p99d-bigcore0-120s-223650.json) | `np167` + PanVK `p99d`, test props `bigcore=0`, `ubo_gather=0` | 29.44 | 33.32 | 33.34 | 49.98 | 49.99 | 66.64 | 93.60% | 224 / 1 | 2,551 (1,744) | 60.0 / 60.4 |
| **[np168b + p99e](results/bench-botw-hot-np168b-p99e-zeroprop-120s-232258.json)** | **promoted `np168b` + `p99e`, zero props** | **29.85** | **33.32** | **33.33** | **33.34** | 49.98 | 66.65 | **98.21%** | 61 / 3 | 2,230 (484) | 60.4 / 60.9 |
| [np168b + p99e mode 7](results/bench-botw-hot-np168b-p99e-mode7-120s-233135.json) | as above, test prop `debug.mesa.panvk.rp4.affinity_mode=7` | 30.00 | 33.32 | 33.33 | 33.33 | 49.98 | 49.99 | 97.60% | 86 / 0 | 2,433 (1,631) | 60.4 / 60.9 |

Screenshots of the promoted run: [pre](shots/botw-np168b-p99e-hot120s-pre.png) /
[end](shots/botw-np168b-p99e-hot120s-end.png).

The `bigcore` probes confirmed the theory: letting the critical threads leave
the throttled `cpu7` lifted the hot road from 25.59 to 27.4–27.7 fps. The rest
came from taking CPU work off Eden's `GPU` thread and PanVK's `VulkanWorker`.

### Tier 2: 15 minutes of continuous hot play

The promoted profile, zero `debug.*` properties, starting pre-heated
([JSON](results/bench-botw-hot-np168b-p99e-soak15m-235858.json),
[pre](shots/botw-np168b-p99e-soak15m-pre.png) / [end](shots/botw-np168b-p99e-soak15m-end.png)):

| Window | Frames | fps | p50 ms | p90 ms | p95 ms | p99 ms | ≤ 2v | AP °C avg |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **All 900.01 s** | **26,724** | **29.69** | 33.32 | **33.33** | **33.34** | 49.99 | **96.77%** | 61.3 (max 61.9) |
| Minutes 0–5 | 8,906 | 29.69 | 33.32 | 33.33 | 33.34 | 49.99 | 96.74% | 60.7 |
| Minutes 5–10 | 8,900 | 29.67 | 33.32 | 33.33 | 33.34 | 49.99 | 96.72% | 61.5 |
| Minutes 10–15 | 8,918 | 29.72 | 33.32 | 33.33 | 33.34 | 49.99 | 96.85% | 61.7 |

No gaps and no frames of five refreshes or more (807 three-refresh and 56
four-refresh frames in 15 minutes). Against the hour's Q3–Q4 at the same AP
temperature (26.29–26.50 fps, p90 49.99 ms, 73–75% on time), p90 and p95 now
stay at 33.33–33.34 ms through the whole soak, and the last five minutes are
as good as the first.

### Tier 3: one hour on the same route as the `np167` hour

The `np167` + `p99c` hour above was played live, without a script, from a
Kakariko save. Its button presses can't be replayed: they were reactions to
the screen, and at a different frame rate the same presses move Link a
different distance. So the `np168b` + `p99e` hour was played to the same
timeline instead ([route](docs/botw-1h-route.md),
[screenshots of both hours every 5 minutes](shots/botw-1h-route-match.jpg)).
It used the same save, settings and recorder (`SurfaceFlinger --latency`,
~0.75 s poll), started cold, and set no `debug.*` properties. Link stayed in
the yard below Impa's house for the first minutes, then talked to Impa and
watched her cutscene (minutes 11.5–15 here, 8–11 in the `np167` hour). He
climbed a cliff around minute 19, then roamed the village and the waterfall
pond until the end. He never left Kakariko and did not die
([summary](results/soak-botw-1h-np168b-p99e-matched-20261219.json),
[`np167` summary](results/soak-botw-1h-np167-p99c-20261218.json),
[card](shots/botw-np168b-p99e-1h-matched.png)).

The two hours reached the same heat: AP peaked at 61.9 °C here and 62.1 °C
before.

| Window | fps `np167` → `np168b` | p90 ms | p95 ms | p99 ms | ≤ 2v | AP °C avg |
|---|---:|---:|---:|---:|---:|---:|
| **All hour** | 27.72 → **29.65** | 49.98 → **33.33** | 49.99 → **33.34** | 66.64 → 49.99 | 83.91% → **96.60%** | 58.0 / 56.9 |
| Q1 (minutes 0–15) | 29.76 → 29.98 | 33.33 → 33.33 | 33.34 → 33.33 | 49.98 → 49.98 | 97.72% → 98.81% | 49.5 / 48.9 |
| Q2 (minutes 15–30) | 28.33 → 29.72 | 49.98 → 33.33 | 49.98 → 33.34 | 50.00 → 49.98 | 87.55% → 97.32% | 59.1 / 56.5 |
| Q3 (minutes 30–45) | 26.29 → 29.44 | 49.99 → 33.33 | 49.99 → 33.49 | 66.65 → 49.99 | 73.15% → 95.03% | 61.4 / 60.7 |
| Q4 (minutes 45–60) | 26.50 → 29.47 | 49.98 → 33.33 | 49.99 → 33.38 | 66.65 → 49.99 | 75.19% → 95.18% | 61.8 / 61.4 |
| While AP ≥ 61 °C (26 / 19 min) | 26.25 → **29.54** | 49.99 → 33.33 | 49.99 → 33.35 | 66.65 → 49.99 | 73.07% → **95.61%** | 61.7 / 61.4 |

The hour had 106,740 frames, no gaps and no stalls over 250 ms. 3,508 frames
took three refreshes, 120 took four and 5 took longer, against 14,193, 1,723
and 139 for `np167`. The longest frame was 149.9 ms (133.5 ms before). By
minute, p90 was 33.3 ms in 55 of 60 minutes (21 before), p95 in 46 (15) and
p99 in 11 (5). In the hottest half about 5% of frames still take three
refreshes, so p95 sits on the edge (33.38–33.49 ms in Q3–Q4) and p99 stays at
50 ms.

An earlier `np168b` + `p99e` hour on an unscripted route measured 29.91 fps
(p90 33.33 ms, p95 33.34 ms, 98.66% within two refreshes;
[summary](results/soak-botw-1h-np168b-p99e-20261219.json),
[card](shots/botw-np168b-p99e-1h-playthrough.png)). It left the village at
minute 43 for lighter open ground and peaked at AP 60.5 °C, so it flattered
the build. The route-matched hour is the comparison to use.

### Eden RP4 `np168b` (`eden/experiments/np168b.patch`)

Six changes to Eden's `GPU` thread, E11–E16, each behind a `debug.eden.*`
property that is on by default (`0` restores `np167`), plus one link option.
`np168b` fixes a first-draw crash that `np168` had with E13 on.

- **E11** (`debug.eden.worker_draws=32`): hands recorded work to `VulkanWorker`
  every 32 draws instead of every 4. The 512-draw flush points are unchanged.
- **E12:** a lockless atomic early-out in `TickWork`; the per-draw
  `AliasedRenderTargetDropMask` result reused from `PrepareDraw`; a
  range-limited `ResetUsageTracking`; cached `debug.eden.ubo_skip` and hot
  Settings reads; and `always_inline` on `Rp4DirtyFlags`.
- **E13** (`ubo_faststream`): streamed uniform buffers skip `FindBuffer`,
  `CreateBuffer` and `TouchBuffer`. In `np168` the skipped binding kept
  `BufferId{}` (`0xFFFFFFFF`), and the bind indexed `slot_buffers` with it.
  `np168b` streams and returns before any `slot_buffers` access; a regression
  test compiles the real `slot_vector.h` and reproduces the old crash.
- **E14** (`fast_desc`): TIC/TSC entries and texture handles are read through
  cached host pointers, invalidated by page-table and device-map epochs.
- **E15** (`fast_cbuf_flush`): `FlushCaching` passes a span instead of a heap
  copy, and query and shader invalidation are batched per call.
- **E16** (`fast_vtx`): vertex and index buffers skip `SynchronizeBuffer` when a
  per-range CPU-write counter is unchanged, and mark usage once per frame.
- **`-Wl,-Bsymbolic-functions`** on `libyuzu-android.so`: `R_AARCH64_JUMP_SLOT`
  relocations fall from 24,922 to 376 (−98.5%), and the library shrinks by
  1.18 MB.

Offline: `test_np168` 36, `test_np167_on_np168` 32, `test_np164` 33,
`test_np165` 8 and `test_np162` 8 suites pass (117 in all) under
ASan/UBSan/TSan. APK `eden-rp4-np168b.apk`, SHA-256
`865f1de5936200cec8df3547d6af7541cac5908859b1608c1e78be80ebefbbe6`, source tree
`f214f70aba7404d25f0ac71e4ac97fb6bdcf8d28`.

### PanVK `6g-afbc-h16-distinct-ta-p99e` (`panvk/experiments/6g-p99d.patch`, `6g-p99e.patch`)

`p99d` added four switches on top of `p99c`; `p99e` rewrote two of them. All
default on, and `0` gives the `p99c` path.

- **P7 v2, thermal-adaptive placement** (`debug.mesa.panvk.rp4.affinity_mode`,
  default 5): reads `/proc/cpufreq/MT_CPU_DVFS_B/cpufreq_freq` once a second.
  Below 1.9 GHz it trips at once; it recovers after 5 straight samples at
  2.3 GHz or more. At speed, the critical (`GPU`, `VulkanWorker`,
  `GPUFencingThrea`), guest and timing threads share all four A78s (`0xf0`).
  When throttled, the critical threads move to the 2.6 GHz `cpu4–6` (`0x70`)
  and guest and timing threads may use any core (`0xff`). The 13 audio and
  helper threads always run on the A55s (`0x0f`). In the promoted hot run the
  log shows the switch following `cpu7` between 2,600 MHz and 1,107–1,820 MHz.
- **P8 v2, per-shader template GPU gather** (`ubo_gather`): each VS/FS variant
  uploads a template of its pushed-UBO words. A draw records one 24-byte item
  per UBO, and one 64-thread `panlib_rp4_ubo_gather_tpl` compute job at the
  head of each batch copies them. In a `rp4.prof=1` hot run, write-combined CPU
  UBO copies fell from 523k–584k/s (70.5–81.4 MB/s, `p99d` with the gather off,
  cool and hot) to **0/s**, with 7.77–8.19 M words/s gathered and 0 fallbacks.
  `VulkanWorker` draw time fell from 324–356 ms/s (cool) and 450–470 ms/s (hot)
  to 184–202 ms/s, and `endR` was 24–28 ms/s.
- **P9** (`wait_noflush`): a timed kbase wait flushes the submit queue only if
  its own atom is still queued: 0–2 flushes and 56–75 skipped per second.
- **P10** (`attr_cache`): a per-command-buffer VS attribute descriptor cache,
  91.2% hits (124k–132k/s).

Offline: 77 `test_p99e` tests plus re-runs of `p99a` (22), `p99b` (21), `p99c`
(35) and `p99d` (61), 216 in all, pass under ASan/UBSan/TSan. Zip SHA-256
`31350d3fcd9bf0f4b0c6db5bec0676a56f18cd152523b50b06abae470f296616`, `.so`
SHA-256 `e26eded54728b04625e246c41347c8637ef255c0442b9b00823e2d94ffb82ca0`,
`refs/p99e/tip` `5df02f1c`.

### Cool scenes and Link's Awakening on the promoted builds

All with zero `debug.*` properties:

| Scene | Run | fps | p50 ms | p90 ms | p99 ms | 1% low | max ms | ≤ 2v (1v for LA) | GPU load | Shots |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Impa's Gate | [r1](results/bench-botw-np168b-p99e-gate-r1-000522.json) / [r2](results/bench-botw-np168b-p99e-gate-r2-000545.json) | 29.98 / 29.98 | 33.32 | 33.33 | 33.38 / 49.98 | 29.95 / 20.01 | 49.99 | 596/600 / 593/600 | 92.5% / 91.0% | [pre](shots/botw-np168b-p99e-gate-r1-pre.png) / [end](shots/botw-np168b-p99e-gate-r1-end.png) |
| Great Plateau Forest | [r1](results/bench-botw-np168b-p99e-forest-r1-000750.json) / [r2](results/bench-botw-np168b-p99e-forest-r2-000813.json) | 30.01 / 30.01 | 33.32 | 33.33 | 33.36 / 33.34 | 29.98 / 29.99 | 49.98 | 599/601 / 600/601 | 89.1% / 91.9% | [pre](shots/botw-np168b-p99e-forest-r1-pre.png) / [end](shots/botw-np168b-p99e-forest-r1-end.png) |
| Link's Awakening, Mabe Village (untouched LA profile, `np168b`) | [r1](results/bench-la-np168b-check-r1-000235.json) | 59.89 | 16.66 | 16.67 | 16.69 | 59.92 | 33.36 | 1,793/1,797 (99.78%) on 1v | 91.2% | [spawn](shots/la-np168b-check-r1-spawn.png) / [end](shots/la-np168b-check-r1-end.png) |

Link's Awakening rose from 59.79 fps on `np167` to 59.89 fps. Grass,
campfires, banners, NPCs, shadows and the HUD rendered correctly in every
linked screenshot. Promoted `Eden RP4 np168b` + `PanVK 6g-afbc-h16-distinct-ta-p99e`
into BotW's profile
([01007EF00011E000.ini](configs/per-game-rp4/01007EF00011E000.ini)) on
2026-12-19; only its driver path changed, and the other 35 profiles are
untouched.


## Metroid Prime Remastered: deep Frigate, hot runs and a one-hour soak on np168b and p99e (2026-12-20)

The 2026-12-15 Frigate result came from the landing pad. This round tested the
rest of the Frigate Orpheon, including the Morph Ball rooms, held Metroid to 60
fps once the handheld was warm, and checked BotW's new driver in Metroid's
profile. The target is p90 at one refresh (16.67 ms), which is 60 fps; frames
under 25 ms count as on time (1v). Every run used Eden RP4 `np168b` (MPR v1.0.0,
720p 1× handheld, NCE) and zero `debug.*` properties. Percentiles are
nearest-rank.

### The whole Frigate on the device

An agent played the Frigate from the landing pad to the save station beside
the Reactor Core Entrance, the last room before the Parasite Queen, driving
the controls over adb while `SurfaceFlinger --latency` recorded every frame.
It used an infinite-energy cheat (a patch to the damage routine from the
public switch-cheats-db) after two earlier attempts died to the fire in the
Emergency Evacuation Area and the Biohazard Containment pirates. At each room
it marked the entry and, in the Morph Ball rooms, rolled for 20 seconds. The
driver was the then-promoted `distinct-ta`
([segments](results/soak-mpr-frigate-route-np168b-dta-20261220.json)):

| Segment | Mode | Time | fps | p90 ms | p99 ms | 1v | 2v / 3v+ frames |
|---|---|---:|---:|---:|---:|---:|---:|
| Deck Beta Conduit Hall | Morph Ball | 20.3 s | 60.02 | 16.67 | 16.68 | 100.0% | 0 / 0 |
| Biotech Research Area 1 | first person | 19.8 s | 59.92 | 16.67 | 16.68 | 99.8% | 2 / 0 |
| Biotech Research Area 1 | Morph Ball | 19.8 s | 59.82 | 16.67 | 16.69 | 99.7% | 4 / 0 |
| Biohazard Containment, lower floor | Morph Ball | 20.7 s | 60.02 | 16.67 | 16.69 | 100.0% | 0 / 0 |
| Cargo Freight Lift to Deck Gamma (heaviest) | Morph Ball | 20.8 s | 59.54 | 16.67 | 16.77 | 99.2% | 10 / 0 |
| Reactor Core Entrance | first person | 20.7 s | 59.78 | 16.67 | 16.70 | 99.6% | 5 / 0 |
| Reactor Core Entrance | Morph Ball | 20.8 s | 59.83 | 16.67 | 16.69 | 99.7% | 4 / 0 |
| **Whole route, landing pad to save station** | all | **7,000 s** | **59.87** | **16.67** | **16.69** | **99.8%** | 770 / 59 |

AP stayed at 48.5–51.3 °C and the CPU peaked at 88.2 °C; Metroid runs far
cooler than BotW (AP 61–62 °C). None of the 20-second samples had a frame of three refreshes or
more; the route's 59 such frames fell in the long segments between samples,
which include room loads, elevator rides and fights (the longest, 166.6 ms,
in the Air Lock).
So Metroid already met the target on `distinct-ta` everywhere on the Frigate;
what was left was to confirm it hot and pick the driver for a release that
also carries BotW.

### Hot runs in the Reactor Core Entrance

The benchmark loads a save made at that save station
(`mpr-rp4-20261220-frigate-bench`, slot 2; the owner's slot 1 is verified
before and restored after every run), walks out into the Reactor Core
Entrance, morphs and rolls a circle while the room's turrets fire, until the
AP sensor reaches 50 °C, about where Metroid levels off. It then records 60
seconds of Morph Ball rolling and 60 seconds of first-person strafing with
view sweeps. A screen classifier drives the menus, so the inputs only start
once the save is loaded. The cheat stays on because Samus has 99 energy
at this point and the turrets keep hitting her.

| Run | Driver | Mode | fps | p90 ms | p95 ms | p99 ms | 1v | 2v | AP °C | GPU load |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [base ball](results/bench-mpr-hot-base-dta-1-hot-ball-040350.json) | `distinct-ta` (then promoted) | Morph Ball | 59.87 | 16.67 | 16.67 | 16.69 | 99.75% | 9 | 50.3 | 59.8% |
| [base fp](results/bench-mpr-hot-base-dta-1-hot-fp-040457.json) | `distinct-ta` | first person | 59.92 | 16.67 | 16.67 | 16.69 | 99.83% | 6 | 50.0 | 41.5% |
| **[p99e ball](results/bench-mpr-hot-p99e-1-hot-ball-041711.json)** | **`distinct-ta-p99e`** | Morph Ball | **59.94** | 16.67 | 16.67 | 16.69 | **99.86%** | 5 | 50.3 | 57.6% |
| **[p99e fp](results/bench-mpr-hot-p99e-1-hot-fp-041819.json)** | **`distinct-ta-p99e`** | first person | 59.87 | 16.67 | 16.68 | 16.70 | 99.75% | 9 | 51.2 | 70.0% |

No run had a frame of three refreshes or more. The `p99e` first-person minute
caught the turrets' lightning across the whole view (70% GPU load against
41.5%) and still kept 99.75% of frames on time. The big core never dropped
below 2,600 MHz, so `p99e`'s thermal placement had nothing to do here. Both
drivers sit at the 60 fps ceiling and differ by a few frames a minute, inside
the spread between runs. `p99e` became Metroid's driver
([010012101468C000.ini](configs/per-game-rp4/010012101468C000.ini); only the
driver path changed), so one driver now serves both games in the release.

**Cheat control.** In the save station, where nothing shoots, three launches
in turn (cheat off, on, off; 60 s Morph Ball each, then a second minute in the
ball because the low pipes keep Samus from unmorphing there):

| Run | fps (minute 1 / 2) | 1v | 2v |
|---|---:|---:|---:|
| [off](results/bench-mpr-hot-save-nocheat-1-hot-ball-042201.json) ([2](results/bench-mpr-hot-save-nocheat-1-hot-fp-042308.json)) | 59.89 / 59.90 | 99.78% / 99.80% | 8 / 7 |
| [on](results/bench-mpr-hot-save-cheat-1-hot-ball-042541.json) ([2](results/bench-mpr-hot-save-cheat-1-hot-fp-042648.json)) | 59.90 / 59.84 | 99.81% / 99.69% | 7 / 11 |
| [off again](results/bench-mpr-hot-save-nocheat-2-hot-ball-042924.json) | 59.88 / — | 99.77% | 8 |

The cheat changes nothing measurable.

**A crash.** About 146 seconds after launch, during the second minute of the
last control run (cheat off), Eden's `GPU` thread crashed with a null pointer
dereference (SIGSEGV at address `0xa8`) in `Tegra::DmaPusher::CallMethod`,
called from `ProcessCommands`. The fault pattern fits a guest command naming a
subchannel with no bound engine. `np165` only inlined `CallMethod` and added a
batched path beside it that takes the same subchannel pointer; neither
changes which engine a subchannel resolves to. It is the only Eden crash in
about seven hours of Metroid on `np168b` today (the route hour above ran 2 h
10 min in one process, and an earlier session about 1.5 h), and none of the
BotW hours on `np168b` crashed. The benchmark scripts now stop sending input
as soon as Eden's process changes, because Android reopened Eden's game list
after the crash and the scripted presses started another game before cleanup
closed it.

### One hour in the Reactor Core Entrance on `p99e`

The promoted profile then ran for one hour in the same room
([mpr_soak.sh](harness/mpr/mpr_soak.sh)): it loaded the save, then alternated
four-minute blocks of Morph Ball rolling and first-person strafing with
charged shots while the turrets fired, with `SurfaceFlinger --latency`
recording the whole time. The handheld was already warm from the control runs
(AP 48.4 °C at the start), and the cheat stayed on
([summary](results/soak-mpr-1h-np168b-p99e-20261220.json)).

![Metroid Prime Remastered one-hour Frigate soak on np168b and p99e](shots/mpr-np168b-p99e-1h-soak.png)

| Window | Frames | fps | 1v | p50 ms | p90 ms | p95 ms | p99 ms | CPU / AP °C | GPU load |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q1 (0–15 min) | 53,936 | 59.91 | 99.82% | 16.66 | 16.67 | 16.67 | 16.69 | 70.8 / 49.2 | 52% |
| Q2 (15–30 min) | 53,947 | 59.92 | 99.84% | 16.66 | 16.67 | 16.67 | 16.69 | 72.5 / 50.2 | 55% |
| Q3 (30–45 min) | 53,885 | 59.91 | 99.81% | 16.66 | 16.67 | 16.67 | 16.69 | 72.2 / 50.3 | 55% |
| Q4 (45–60 min) | 53,907 | 59.93 | 99.85% | 16.66 | 16.67 | 16.67 | 16.69 | 74.7 / 51.4 | 60% |
| Morph Ball blocks | 110,956 | 59.93 | 99.84% | 16.66 | 16.67 | 16.67 | 16.69 | | |
| First-person blocks | 101,783 | 59.91 | 99.82% | 16.66 | 16.67 | 16.67 | 16.69 | | |
| **Whole hour** | **215,675** | **59.92** | **99.83%** | 16.66 | **16.67** | **16.67** | **16.69** | 72.5 / 50.3 | 55.5% |

p90, p95 and p99 stayed at one refresh (under 16.8 ms) in all 60 minutes.
Over the hour, 215,308 frames took one refresh, 366 took two (0.17%) and one
took three (49.99 ms); none took longer, and p99.9 was 33.33 ms. The 2,936
frames outside the two kinds of block are the switches between them. The
capture had no gaps, Eden stayed in the foreground in one process for the
whole hour and nothing crashed. AP averaged 50.3 °C (peak 52.7 °C) and the CPU
72.5 °C (peak 81.3 °C); the big core stayed at 2,600 MHz and the GPU at
836 MHz with 55.5% average load, and Eden used 4.64 GiB on average. Leaving
out 1.5 s either side of the 17 screenshots changes no percentile.

Metroid Prime Remastered meets its target, p90 at 60 fps, through an hour at
its steady temperature on the same build and driver that hold Breath of the
Wild at 30 fps. Both games ship together in the
[rp4-np168b setup kit](https://github.com/gazhenko/rp4pro-switch-tuning/releases/tag/rp4-np168b),
with the standalone [Metroid profile](configs/mpr-standalone/010012101468C000.ini)
that bakes in the settings that were global on the test device.

## Mario Kart 8 Deluxe: full cups and a one-hour Grand Prix soak on np168b (2026-12-20)

Earlier Mario Kart results came from Mario Kart Stadium in 50cc, a few minutes at a time.
This round played whole 150cc cups, chosen for their heavier tracks, from boot until the
handheld was at full heat. It then ran one hour of Grand Prix, compared Breath of the
Wild's driver against Mario Kart's own, and packaged the result with the other two games. The target
is p90 at one refresh (16.67 ms), which is 60 fps. Frames under 25 ms count as on time (1v).
Every run used Eden RP4 `np168b` with zero `debug.*` properties and the base game, version 1.0.0. That
version is 32-bit, so it runs on Dynarmic, not NCE. The resolution was 720p (1× handheld).
Percentiles are nearest-rank.

### How a cup is driven

No human drove. [`harness/mk8`](harness/mk8/README.md) launches the game and goes
through the menus by reading the screen: title, Single Player, Grand Prix, 150cc, then the
character and kart as saved, then the cup. From race 1, `SurfaceFlinger --latency`
records every frame. The autopilot holds A, and Smart Steering keeps the kart on the
track. A is released and pressed again every 5 s so menus register it, and L fires
an item every 15 s. The kart usually finishes mid-pack, so the screen stays busy with other
karts. A screen read every 4 s marks each race's start and end, and it counts as part of the measured load.
Before every run the owner's `userdata.dat` was checked against the backup taken that
morning, and it was restored afterwards, because a Grand Prix writes trophies into it.

### Special Cup from a cool start, four configurations

The Special Cup is Cloudtop Cruise, Bone-Dry Dunes, Bowser's Castle and Rainbow Road.
Each run launched once the AP sensor had cooled to about 47 °C. By race 3 the
CPU sensor read 100 °C and the big core (cpu7) was throttling. The real clock comes from
`/proc/cpufreq/MT_CPU_DVFS_B`, since `scaling_cur_freq` does not show the
thermal cap.

| Run | Whole cup fps | p90 / p95 / p99 ms | 1v | Cloudtop | Bone-Dry | Bowser's Castle (fps, p90) | Rainbow Road | cpu7 MHz in Bowser's Castle |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **[Promoted, global PanVK `5m`](results/bench-mk8d-np168b-special-base5m-1-103119.json)** | **57.71** | **16.67** / 16.68 / 33.33 | 96.42% | 59.69 | 59.19 | **54.98, 16.68** | 57.82 | 1,777 |
| [BotW's driver `distinct-ta-p99e`](results/bench-mk8d-np168b-special-p99e-1-101131.json) | 56.75 | 16.67 / 33.31 / 33.33 | 94.59% | 59.86 | 58.29 | 53.95, 33.31 | 54.97 | 2,348 |
| [`5m`, guest spins 0, idle wait 0](results/bench-mk8d-np168b-special-nospin-1-105121.json) | 55.80 | 16.68 / 33.32 / 33.33 | 92.81% | 59.27 | 56.79 | 52.54, 33.32 | 55.10 | 1,851 |
| [`5m`, CPU accuracy Unsafe](results/bench-mk8d-np168b-special-unsafe-1-111121.json) | 57.81 | 16.67 / 16.68 / 33.33 | 96.63% | 59.91 | 58.94 | 55.22, 16.68 | 58.09 | 1,751 |

Every run held 60 fps through the first race and dipped on Bowser's Castle, the
heaviest track, once the handheld was hot. On `5m` that race's p90 stayed at one
refresh (16.68 ms) while about 9% of its frames took two.

**`p99e` is slower here although its clock is higher.** BotW's driver keeps
cpu7 nearer full speed (2,348 against 1,777 MHz in Bowser's Castle). When cpu7 throttles, its
thermal placement (mode 5) moves the game, timing and GPU threads off the big
cores (game threads may then use any core, including the four
efficiency cores). That helps BotW, but Mario Kart's three
game threads are what limit it, and they slow down on the small cores. `5m` keeps Eden's
threads on cpu4–7 regardless (`debug.mesa.panvk.bigcore` default `f0`). Bowser's Castle
fell to p90 33.31 ms on `p99e`, and Rainbow Road to 54.97 fps against 57.82. Mario
Kart stays on `5m`.

**Lock spinning is worth its heat.** The profile spins up to 16,384 times on a
guest lock and waits 8 µs before sleeping. Turning both off to save power made every race after the
first slower (Bowser's Castle 52.54 fps, p90 33.32 ms). The spinning costs less
heat than the wake-ups it avoids.

**CPU accuracy Unsafe** came within 0.1 fps of the promoted profile over the cup
(57.81 against 57.71). That is inside the run-to-run spread, so the profile keeps
Auto, as it did after the [np47 trial](#mk8d-grand-prix-cpu-accuracy-unsafe-np47-2026-12-12).

An earlier run of the same cup on `5m`, the first visit to these tracks with
shaders still compiling, [averaged 58.89 fps](results/bench-mk8d-np168b-special-explore-093404.json)
over 15 minutes, with p90 16.67 ms in every minute. It ran about 2 °C cooler (AP)
through Bowser's Castle. The promoted profile already met the target at full heat,
and nothing tried beat it, so it went into the hour unchanged.

### One hour of Grand Prix on the promoted profile

[`mk8_soak.sh`](harness/mk8/mk8_soak.sh) launched the game once AP was below 47 °C. It then
played 150cc Grand Prix for one hour, switching cups after every fourth race, while
`SurfaceFlinger --latency` recorded every frame. The plan was the Special, Lightning,
Triforce and Bell Cups. After the Lightning Cup the game showed a new-part unlock. That screen
took one of the scripted menu presses, so the D-pad move to the next cup landed on the
kart screen and the Lightning Cup started again. The same happened at the next change.
The hour was therefore the Special Cup and then the Lightning Cup three times (Tick-Tock Clock,
Piranha Plant Slide, Grumble Volcano, N64 Rainbow Road): 14 finished races and part of a 15th. The
labels in `cups.jsonl` were corrected from the cup-grid screenshots.
A first attempt was stopped after 12 minutes. In its first race an item pushed the kart into a
wall on Cloudtop Cruise. Smart Steering never reverses, so the kart stayed there for six
minutes. [`scenelog.py`](harness/mk8/scenelog.py) now detects a frozen view, and the
autopilot backs out. The hour below never needed it: every read moved by a score of
19 or more, against a stuck threshold of 6
([summary](results/soak-mk8d-1h-np168b-5m-20261220.json)).

![Mario Kart 8 Deluxe one-hour Grand Prix soak on np168b and PanVK 5m](shots/mk8d-np168b-5m-1h-soak.png)

| Window | Frames | fps | 1v | p90 ms | p95 ms | p99 ms | CPU / AP °C | cpu7 MHz |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Q1 (0–15 min) | 51,205 | 56.92 | 95.02% | 16.67 | 16.73 | 33.33 | 97.7 / 60.3 | 2,087 |
| Q2 (15–30 min) | 51,024 | 56.67 | 94.53% | 16.68 | 33.31 | 33.33 | 98.7 / 62.9 | 1,926 |
| Q3 (30–45 min) | 50,016 | 55.61 | 92.64% | 16.68 | 33.32 | 33.33 | 98.6 / 63.3 | 1,923 |
| Q4 (45–60 min) | 50,563 | 56.13 | 93.52% | 16.68 | 33.32 | 33.33 | 98.7 / 63.4 | 1,859 |
| Special Cup, 4 races | 46,320 | 56.96 | 94.79% | 16.67 | 33.31 | 33.33 | | |
| Lightning Cup, 10 races and part of an 11th | 125,004 | 55.80 | 92.58% | 16.68 | 33.32 | 33.33 | | |
| Menus, results and loading | 31,484 | 57.56 | 98.07% | 16.67 | 16.68 | 33.33 | | |
| **Whole hour** | **202,808** | **56.33** | **93.93%** | **16.68** | 33.32 | 33.33 | 98.4 / 62.5 | 1,949 |

The hour met the target. Its p90 was 16.675 ms, inside one refresh. Of the frames, 190,506 took one
refresh, 11,934 took two (5.88%) and 368 took three or more. Forty-two frames exceeded 100 ms.
Forty-one of them fell in menus and race loads, including the longest (699.8 ms, as the menus
loaded Grumble Volcano). The other was a 116.6 ms frame in the middle of the last race. p90 stayed at
one refresh in 45 of the 60 minutes. The 15 minutes that missed came from two tracks at full heat:

| Track (all passes in the hour) | fps | p90 ms | 1v |
|---|---:|---:|---:|
| Cloudtop Cruise | 59.59 | 16.67 | 99.29% |
| Bone-Dry Dunes | 58.54 | 16.67 | 97.61% |
| Tick-Tock Clock | 58.19 | 16.67 | 96.91% |
| Rainbow Road (Special) | 56.62 | 16.68 | 94.04% |
| N64 Rainbow Road | 56.57 | 16.68 | 93.99% |
| Piranha Plant Slide | 56.51 | 16.68 | 93.89% |
| **Bowser's Castle** | **53.79** | **33.31** | 88.79% |
| **Grumble Volcano** | **52.79** | **33.32** | 86.56% |

Both are lava tracks. On them the CPU sensor sat at 100–102 °C and cpu7 averaged
about 1.8 GHz instead of 2.6. The GPU stayed at 836 MHz with 60–70% load. The Special Cup run
from a cooler start, before the hour, kept Bowser's Castle at p90 16.68 ms. These two tracks fall
to 30 fps for about one frame in ten once the handheld is fully hot.

The capture had no gaps. Eden stayed in the foreground in one process for the hour, and nothing
crashed. AP averaged 62.5 °C (peak 64.2 °C), the hottest of the three games, and the CPU averaged
98.4 °C (peak 102.6 °C). Eden used 5.42 GiB on average. Leaving out 1.5 s on either side of the
15 milestone screenshots changes no percentile.

Over the hour Mario Kart 8 Deluxe held p90 at 60 fps, on Eden RP4 `np168b` with its own driver
`5m`, but only in 45 of its 60 minutes. It first shipped with Breath of the Wild and Metroid in a
three-game setup kit, `rp4-np168b-r2`. That release was withdrawn the same day, because the lava
tracks do not hold the target. A soak now passes only when p90 is within budget over the hour and in
at least 90% of its minutes, and Mario Kart gets a guide once it does. Breath of the Wild (55 of 60
minutes) and Metroid (60 of 60) keep the [rp4-np168b kit](https://github.com/gazhenko/rp4pro-switch-tuning/releases/tag/rp4-np168b).
The withdrawn kit included the standalone [Mario Kart profile](configs/mk8-standalone/0100152000022000.ini), which
bakes in 18 settings that were global on the test device and points at the `5m` driver. Building
it exposed a bug in [`make_standalone.py`](harness/mpr/make_standalone.py): it replaced
settings the game already set per-game (Mario Kart's `fast_gpu_time=2`) with the global
values. It now keeps them. The Metroid and BotW kit profiles were not affected.

### A driver that keeps Mario Kart off a throttled cpu7 (`p99f-mk8`)

In the hour, the slowest minutes came while cpu7 averaged 1.5–1.9 GHz, and it often sat at 659 MHz.
The GPU never limited it: 836 MHz with 60–70% load. MediaTek's thermal policy slows cpu7 without
telling the scheduler, because `scaling_cur_freq` still reads 2.6 GHz. So a profile taken in a race on
`5m` showed every heavy thread spending part of its time on cpu7:

| Thread | CPU, cool (one core = 100%) | CPU, whole hot cup |
|---|---:|---:|
| `CPUCore_0` | 69% | 73% |
| `CPUCore_1` | 52% | 53% |
| `CPUCore_2` | 46% | 48% |
| `GPU` | 33% | 45% |
| `VulkanWorker` | 23% | 28% |
| timing threads (`HostTiming`, `VulkanPresent`, `CPUCore_3`, `nvservices`) together | 8.5% | 9.2% |

[`p99f-mk8`](panvk/README.md#mario-kart-off-a-throttled-cpu7-p99f-mk8-not-promoted) is `p99e` with a new
default placement, mode 8. While cpu7 runs at speed it is `5m`'s: every heavy thread on cpu4–7. Once
cpu7 drops below 1.9 GHz, the GPU threads and the three guest cores move to cpu4–6 and the timing
threads to cpu0–3 and cpu7. They move back after 5 s at 2.3 GHz or more. It ships as a default in
the zip, with no `debug.*` property. Each run was a 150cc Special Cup, as above.

| Run | Launch AP | Whole cup fps | p90 / p95 ms | 1v | Bowser's Castle (fps, p90) | Rainbow Road | cpu7 / cpu4–6 MHz in Bowser's Castle |
|---|---:|---:|---:|---:|---:|---:|---:|
| [**`5m`, earlier today**](results/bench-mk8d-np168b-special-base5m-1-103119.json) | 46.5 °C | **57.71** | 16.67 / 16.68 | 96.42% | **54.98, 16.68** | 57.82 | 1,777 / 2,485 |
| [**`5m`, control**](results/bench-mk8d-np168b-special-base5m-2-152044.json) | 46.7 °C | **57.11** | 16.67 / 16.69 | 95.28% | **54.45, 16.72** | 57.05 | 1,754 / 2,476 |
| [`p99f-mk8`, mode 8](results/bench-mk8d-np168b-special-p99fmk8-2-150048.json) | 46.7 °C | 56.88 | 16.67 / 33.30 | 94.90% | 53.27, 33.32 | 56.42 | 2,300 / 2,400 |
| [`p99f`, mode 0 (diagnostic build)](results/bench-mk8d-np168b-special-p99fm0-1-154134.json) | 43.7 °C | 57.36 | 16.67 / 16.69 | 95.66% | 54.87, 16.69 | 56.39 | 1,763 / 2,441 |
| [`p99e`, mode 5](results/bench-mk8d-np168b-special-p99e-1-101131.json) | 47.4 °C | 56.75 | 16.67 / 33.31 | 94.59% | 53.95, 33.31 | 54.97 | 2,348 / 2,570 |
| [`p99f-mk8`, cold start](results/bench-mk8d-np168b-special-p99fmk8-1-144215.json) | 34.7 °C | 58.37 | 16.67 / 16.68 | 97.55% | 56.51, 16.67 | 58.50 | 2,348 / 2,566 |

The driver did what it was built to do. In the comparable run it flipped 84 times, each logged as
`rp4 affinity: mode=8 b_khz=658750 -> throttled: crit 3 -> 0x70, guest 3 -> 0x70, timing 5 -> 0x8f`,
and the thread samples showed the guest cores limited to cpu4–6 while hot. It still lost:
0.5 fps under `5m`'s two-run mean over the cup, 1.4 fps on Bowser's Castle, and that race's p90 went
to 33.32 ms. Freed of the heavy threads, cpu7 ran faster (2,300 against about 1,770 MHz), but cpu4–6
ran slower (2,400 against about 2,480). The five heavy threads need about 2.5 cores when hot, and
three cores could not carry them. The thermal limit acts on power across the big cores, so the
work does better spread over four cores at a lower clock.

The first run is left out of the comparison: it launched at 34.7 °C after the build, and its 58.37 fps
reflects the cooler start. The diagnostic build is the same driver with mode 0, `5m`'s blanket
0xf0, as the default. It matched `5m` (57.36 fps, Bowser's Castle p90 16.69 ms), although it launched
about 3 °C cooler. The `p99` stack itself costs Mario Kart nothing. Both `p99e` and `p99f-mk8` lost
because they move work off cpu7, `p99e` to every core and `p99f-mk8` to cpu4–6. Mario Kart stays on
`5m`.

### Timing and audio threads on the little cores (`p99g-mk8`)

`p99f-mk8` showed that the five heavy threads need all four big cores. [`p99g-mk8`](panvk/README.md#timing-threads-on-the-little-cores-p99g-mk8-not-promoted)
keeps them there and moves the light threads out of their way. Its default placement, mode 9, is fixed,
with no thermal switch. The GPU threads, the three guest cores and `nvservices` run on cpu4–7 (0xf0).
`HostTiming`, `VulkanPresent`, `CPUCore_3` and the audio threads run on cpu0–3 (0x0f). The thread
samples confirmed it: on the little cores `HostTiming`, `VulkanPresent` and `DSP_AudioRender` each used
about 8% of an A55, and `nvservices` stayed on cpu4–7. The aim was to hand back to the big cores the
roughly 9% of a core the timing threads took there, under the same power limit.

The chain first spun all eight cores for ten minutes, so that the board started as heat-soaked as it is
mid-cup. It then alternated the drivers, and each run launched once AP was below 47.5 °C. The cup
now starts from [`pick_cup.sh`](harness/mk8/pick_cup.sh), which reads the cursor off the cup grid
instead of counting presses.

| Run | Started | Launch AP | Whole cup fps | p90 / p95 ms | 1v | Bowser's Castle (fps, p90) | Rainbow Road | cpu7 / cpu4–6 MHz in Bowser's Castle |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [`p99g-mk8`, first](results/bench-mk8d-np168b-special-p99g-1-175905.json) | 17:59 | 45.6 °C | 58.35 | 16.67 / 16.68 | 97.50% | 58.52, 16.67 | 57.44 | 2,158 / 2,575 |
| [**`5m`, control**](results/bench-mk8d-np168b-special-base5m-3-182031.json) | 18:20 | 47.0 °C | **57.44** | 16.67 / 16.68 | 95.95% | **57.04, 16.67** | 56.03 | 1,931 / 2,503 |
| [`p99g-mk8`, second](results/bench-mk8d-np168b-special-p99g-2-184226.json) | 18:42 | 47.1 °C | 57.44 | 16.67 / 16.69 | 95.91% | 57.09, 16.68 | 55.89 | 2,053 / 2,473 |

It is a tie. The first run led the control by 0.9 fps, and by 1.5 fps on Bowser's Castle. The second
matched the control to the hundredth, over the cup and on Bowser's Castle. Across its three runs today `5m` has ranged
from 57.11 to 57.71 fps over the cup, and from 54.45 to 57.04 fps on Bowser's Castle alone. A single
race moves by more than any driver change tried so far, so only whole cups count. On those, `p99g-mk8`
averages 57.90 fps over two runs and `5m` 57.42 over three, too close to call. The `p99` stack again
loaded the GPU less (58% against 61%) without changing the frame rate.

### A second hour of Grand Prix, on `p99g-mk8`: 55 of 60 minutes

The second hour ran on `p99g-mk8`, set as the game's driver for the run, from AP 46.8 °C (CPU 58.7 °C),
with the same profile, autopilot and recorder as the first. Cup changes now go through
[`pick_cup.sh`](harness/mk8/pick_cup.sh), which reads the cursor off the cup grid, so the new-part screens
no longer derail them. The first two changes landed. The third came one race late:
[`scenelog.py`](harness/mk8/scenelog.py) never saw Hyrule Circuit start, because on that track the coin
counter shows rupees. It counted 11 races at the end of the Triforce Cup. The autopilot's presses then
started the Triforce Cup again, and when the twelfth race ended the change to the Bell Cup found the
next race already starting and stayed. The hour was the Special, Lightning and Triforce Cups, then the
Triforce Cup again up to Ice Ice Outpost: 14 finished races and part of a 15th, and no Bell Cup. The
labels were corrected by hand. Hyrule Circuit's start and end come from its load stall and the GPU load,
and the [summary](results/soak-mk8d-1h-np168b-p99g-mk8-20261220.json) marks every corrected event.
[`mk8d_hud.py`](harness/mk8d_hud.py) now accepts the green rupee in the coin's place, and it reads every
screenshot from the hour correctly.

![Mario Kart 8 Deluxe one-hour Grand Prix soak on np168b and PanVK p99g-mk8](shots/mk8d-np168b-p99g-mk8-1h-soak.png)

| Window | fps | 1v | p90 ms | p95 ms | p99 ms | CPU / AP °C |
|---|---:|---:|---:|---:|---:|---:|
| Q1 (0–15 min) | 57.74 | 96.36% | 16.67 | 16.68 | 33.33 | 98.3 / 61.1 |
| Q2 (15–30 min) | 56.57 | 94.36% | 16.68 | 33.31 | 33.33 | 98.2 / 62.9 |
| Q3 (30–45 min) | 57.01 | 95.19% | 16.68 | 16.71 | 33.33 | 98.5 / 63.4 |
| Q4 (45–60 min) | 56.41 | 94.16% | 16.68 | 33.31 | 33.33 | 98.1 / 63.4 |
| Special Cup, 4 races | 57.64 | 95.92% | 16.67 | 16.69 | 33.33 | |
| Lightning Cup, 4 races | 56.32 | 93.53% | 16.68 | 33.32 | 33.33 | |
| Triforce Cup, 6 races and part of a 7th | 56.40 | 93.74% | 16.68 | 33.32 | 33.33 | |
| Menus, results and loading | 57.87 | 98.37% | 16.67 | 16.68 | 33.32 | |
| **Whole hour** | **56.93** | **95.03%** | **16.675** | 16.84 | 33.33 | 98.3 / 62.7 |

**The hour passes.** p90 was 16.675 ms over the hour and stayed within budget in **55 of the 60 minutes**,
against the 54 a pass needs. Of the 204,973 frames, 194,779 took one refresh, 9,890 took two and 304 took
three or more. The five minutes that missed were Grumble Volcano (minutes 27–29) and Hyrule Circuit
(48–49), with the CPU at 100 °C and cpu7 averaging 1.66–1.76 GHz. Bowser's Castle held all four of its
minutes this time.

| Track (all passes in the hour) | fps | p90 ms | 1v | cpu7 MHz |
|---|---:|---:|---:|---:|
| Cloudtop Cruise | 59.57 | 16.67 | 99.24% | 2,482 |
| Tick-Tock Clock | 58.41 | 16.67 | 97.28% | 2,034 |
| Bone-Dry Dunes | 57.91 | 16.67 | 96.42% | 2,025 |
| Piranha Plant Slide | 57.50 | 16.68 | 95.67% | 1,935 |
| Rainbow Road (SNES), 2 | 57.19 | 16.68 | 95.17% | 1,748 |
| Bowser's Castle | 56.92 | 16.68 | 94.64% | 1,917 |
| Ice Ice Outpost, 1 and part of a 2nd | 56.88 | 16.68 | 94.60% | 1,946 |
| Rainbow Road (N64) | 56.57 | 16.68 | 94.01% | 1,812 |
| Wario's Gold Mine, 2 | 56.54 | 16.68 | 93.94% | 1,701 |
| Rainbow Road (Special) | 56.24 | 16.68 | 93.36% | 1,806 |
| **Hyrule Circuit** | **54.32** | **33.28** | 89.94% | 1,743 |
| **Grumble Volcano** | **53.50** | **33.31** | 87.98% | 1,707 |

Most of the gain over the first hour comes from the route, not the driver. `p99g-mk8` tied `5m` in the
Special Cup A/B. Grumble Volcano missed three minutes here; in the first hour it ran three times and
missed 11. Bowser's Castle went from three missed minutes to none, which is within the 54.45–57.04 fps
spread the race showed on `5m` alone.

The capture has two gaps, where SurfaceFlinger's frame history ran past the recorder's overlap: about
0.30 s at 20 min 13 s and 0.15 s at 21 min 5 s. That is at most about 27 frames. Minutes 21 and 22 had
5.6% and 0.8% of frames late, so their p90 would stay at one refresh even if every missing frame was
late. Eden stayed in the foreground in one process, and nothing crashed. AP averaged 62.7 °C (peak 64.4 °C)
and the CPU 98.3 °C (peak 102.6 °C).

The route missed the Bell Cup and the pass had one minute to spare, so a guide waits for a confirmation
hour on the full route. That run started at 20:07.

### The full route on `p99g-mk8`: 53 of 60 minutes, one short

The confirmation hour used the same driver, profile and start (AP 46.5 °C, CPU 58.8 °C). All three cup
changes landed, so the hour was the planned Special, Lightning, Triforce and Bell Cups: 14 finished races
and part of Super Bell Subway.

![Mario Kart 8 Deluxe one-hour Grand Prix soak on the full route, np168b and PanVK p99g-mk8](shots/mk8d-np168b-p99g-mk8-1h-soak-full-route.png)

| Window | fps | 1v | p90 ms | p95 ms | p99 ms | CPU / AP °C |
|---|---:|---:|---:|---:|---:|---:|
| Q1 (0–15 min) | 57.13 | 95.28% | 16.67 | 16.70 | 33.33 | 98.6 / 61.5 |
| Q2 (15–30 min) | 56.38 | 94.04% | 16.68 | 33.31 | 33.33 | 98.3 / 63.3 |
| Q3 (30–45 min) | 56.96 | 95.10% | 16.68 | 16.73 | 33.33 | 98.2 / 63.4 |
| Q4 (45–60 min) | 56.79 | 94.87% | 16.68 | 33.30 | 33.33 | 98.0 / 63.3 |
| Special Cup, 4 races | 57.01 | 94.79% | 16.68 | 33.31 | 33.33 | |
| Lightning Cup, 4 races | 55.97 | 92.93% | 16.68 | 33.32 | 33.33 | |
| Triforce Cup, 4 races | 56.20 | 93.28% | 16.68 | 33.32 | 33.33 | |
| Bell Cup, 2 races and part of a 3rd | 57.78 | 96.20% | 16.67 | 16.69 | 33.33 | |
| **Whole hour** | **56.82** | **94.82%** | **16.675** | 33.30 | 33.33 | 98.3 / 62.9 |

**The hour does not pass.** p90 was 16.675 ms overall, but it stayed within budget in only **53 of the
60 minutes**, one short of the 54 a pass needs. Grumble Volcano missed three minutes, Hyrule Circuit
three and N64 Rainbow Road one. That last minute had 10.2% of its frames late, just over the 10% that
moves p90 to a second refresh. Every track that missed ran with cpu7 at 1.67–1.83 GHz and the CPU at
100 °C. The Bell Cup was among the lighter cups: Neo Bowser City 57.36 fps, Ribbon Road 58.26.

| Track | fps | p90 ms | 1v | cpu7 MHz |
|---|---:|---:|---:|---:|
| Cloudtop Cruise | 59.16 | 16.67 | 98.58% | 2,444 |
| Tick-Tock Clock | 58.68 | 16.67 | 97.77% | 2,130 |
| Ribbon Road | 58.26 | 16.67 | 97.01% | 2,131 |
| Super Bell Subway (part) | 57.50 | 16.68 | 95.62% | 1,357 |
| Rainbow Road (SNES) | 57.41 | 16.68 | 95.49% | 1,721 |
| Neo Bowser City | 57.36 | 16.68 | 95.50% | 2,059 |
| Wario's Gold Mine | 57.11 | 16.68 | 94.93% | 1,772 |
| Piranha Plant Slide | 56.74 | 16.68 | 94.43% | 1,776 |
| Bowser's Castle | 56.70 | 16.68 | 94.20% | 1,980 |
| Bone-Dry Dunes | 56.47 | 16.68 | 93.79% | 1,917 |
| Ice Ice Outpost | 56.46 | 16.68 | 93.78% | 2,009 |
| Rainbow Road (N64) | 55.88 | 16.68 | 92.67% | 1,780 |
| Rainbow Road (Special) | 55.82 | 16.68 | 92.54% | 1,846 |
| **Hyrule Circuit** | **54.13** | **33.31** | 89.25% | 1,823 |
| **Grumble Volcano** | **53.10** | **33.32** | 87.23% | 1,674 |

The capture has two gaps, about 0.60 s at 12 min 10 s and 0.02 s at 13 min 19 s. They could hide at most
36 frames in minute 13 and one in minute 14, which had 2.9% and 8.2% of their frames late. Both pass
even if every missing frame was late. Nothing crashed.

Across three hours, Mario Kart sits on the line. On `p99g-mk8` the two hours held 55 and 53 of 60
minutes, and the one on the planned route missed. Grumble Volcano and Hyrule Circuit miss about three
minutes per visit, and a minute elsewhere tips over now and then. Mario Kart stays at **passes short
runs** and gets no guide. The site now counts the most recently recorded hour. The cards mark a minute
count below 90% with a red ✗; the first hour's card is re-rendered with it.

### The fan at 100%: 59 of 60 minutes

Every missed minute so far came with the CPU at 100 °C and cpu7 throttled. The quick-settings fan
on the RP4 Pro has a Custom mode, available in High Performance, whose slider sets the fan speed. The
setup guide's Sport mode runs the fan at half speed: the Retroid settings app writes PWM 260 of 520 to
`fan_pwm`. Custom at 100% writes 520. The test sets the same two system settings the tile writes
(`fan_mode` 6, `fan_speed` 100) and reads back PWM 520. The cool-down before each hour still runs on
Sport, so only the fan during the hour changes. The driver and profile are the same as in the two
`p99g-mk8` hours.

The first try stalled. At the second cup change an `adb exec-out screencap` in `mk8_rotate.sh` never
returned, and the recorder ran out its hour while the autopilot waited in a menu. Every adb call in the
Mario Kart scripts now has a 30 s deadline ([`adb_deadline.sh`](harness/mk8/adb_deadline.sh)). That
run's first 31 minutes, the Special and Lightning Cups from AP 46.4 °C, still compare like for like
with the two Sport hours. The table covers the same eight races in each:

| First eight races (Special and Lightning Cups) | Fan 100% | Sport, full route | Sport, previous hour |
|---|---:|---:|---:|
| Minutes with p90 at one refresh | 30 of 31 | 29 of 32 | 29 of 32 |
| fps | 58.36 | 56.68 | 57.11 |
| Frames late (two or more refreshes) | 2.5% | 5.5% | 4.7% |
| Grumble Volcano late | 8.1% | 12.8% | 12.0% |
| cpu7 / AP | 2,298 MHz / 60.2 °C | 2,015 MHz / 62.5 °C | 2,028 MHz / 62.1 °C |

The full hour ran after the fix, from AP 42.3 °C after the stalled run's long idle. The fourth cup
change missed again. This time the cup grid reader saw the grid but not the cursor on the Triforce
medal, which pulses when selected, and the pick script pressed A on it. The hour was therefore the
Special, Lightning and Triforce Cups, then the Triforce Cup again: 15 races, all finished. The label was
corrected by hand. [`cup_grid.py`](harness/mk8/cup_grid.py) now reports a grid with an unclear cursor
as such, and [`pick_cup.sh`](harness/mk8/pick_cup.sh) reads it again, nudging the cursor if needed,
instead of pressing A. It reads every saved grid correctly, the failed one included.

![Mario Kart 8 Deluxe one-hour Grand Prix soak with the fan at 100%, np168b and PanVK p99g-mk8](shots/mk8d-np168b-p99g-mk8-fan100-1h-soak.png)

| Window | fps | 1v | p90 ms | p95 ms | p99 ms | CPU / AP °C |
|---|---:|---:|---:|---:|---:|---:|
| Q1 (0–15 min) | 58.85 | 98.34% | 16.67 | 16.68 | 33.32 | 95.6 / 58.1 |
| Q2 (15–30 min) | 58.17 | 97.27% | 16.67 | 16.68 | 33.33 | 96.3 / 60.2 |
| Q3 (30–45 min) | 58.92 | 98.58% | 16.67 | 16.68 | 33.32 | 96.8 / 60.6 |
| Q4 (45–60 min) | 58.72 | 98.13% | 16.67 | 16.68 | 33.32 | 97.2 / 60.8 |
| Special Cup, 4 races | 58.91 | 98.19% | 16.67 | 16.68 | 33.32 | |
| Lightning Cup, 4 races | 58.30 | 97.12% | 16.67 | 16.68 | 33.33 | |
| Triforce Cup, 7 races | 58.98 | 98.27% | 16.67 | 16.68 | 33.32 | |
| Menus, results and loading | 58.03 | 98.75% | 16.67 | 16.68 | 33.32 | |
| **Whole hour** | **58.66** | **98.08%** | **16.671** | **16.678** | 33.32 | 96.5 / 59.9 |

**The hour passes with room to spare.** p90 stayed within budget in **59 of 60 minutes** and p95 in 56.
The one miss was minute 27 on Grumble Volcano, with 10.4% of frames late. The next worst minute had
7.5%. Of the 211,166 frames, 207,113 took one refresh, 3,835 took two and 218 took three or more. The
capture had no gaps, and nothing crashed. cpu7 averaged 2,360 MHz over the hour, against 1,949–2,023 MHz
in the three Sport hours, and AP 59.9 °C against 62.5–62.9 °C. The CPU still peaked at 102.1 °C.

| Track (all passes in the hour) | fps | p90 ms | 1v | cpu7 MHz |
|---|---:|---:|---:|---:|
| Tick-Tock Clock | 59.71 | 16.67 | 99.48% | 2,524 |
| Cloudtop Cruise | 59.66 | 16.67 | 99.41% | 2,593 |
| Rainbow Road (SNES), 2 | 59.56 | 16.67 | 99.24% | 2,395 |
| Piranha Plant Slide | 59.46 | 16.67 | 99.07% | 2,434 |
| Ice Ice Outpost, 2 | 59.24 | 16.67 | 98.70% | 2,322 |
| Rainbow Road (N64) | 59.01 | 16.67 | 98.31% | 2,301 |
| Bone-Dry Dunes | 58.94 | 16.67 | 98.24% | 2,536 |
| Wario's Gold Mine, 2 | 58.93 | 16.67 | 98.19% | 2,233 |
| Bowser's Castle | 58.90 | 16.67 | 98.28% | 2,441 |
| Rainbow Road (Special) | 58.20 | 16.67 | 96.90% | 2,207 |
| Hyrule Circuit | 57.79 | 16.67 | 96.19% | 2,099 |
| Grumble Volcano | 55.76 | 16.68 | 92.59% | 1,924 |

Every track, Grumble Volcano included, now holds p90 at one refresh over its race. The fan is louder
than Sport, which is the cost. Since the earlier single-hour pass did not hold up, a guide waits for a
second fan hour on the planned route, which started at 00:04 from AP 45.9 °C.

### The confirmation, fan at 100% on the planned route: 60 of 60 minutes

The second fan hour launched at AP 45.9 °C (CPU 59.6 °C), as the Sport hours did, and all three cup
changes landed: Special, Lightning, Triforce and Bell, 14 finished races and part of Super Bell Subway.
The card now starts each cup at the mark logged when its change began. In this hour the race reader
saw Tick-Tock Clock 19 s before the cup picker logged the Lightning Cup, which had put that race in the
Special Cup. The earlier hours' tables do not change.

![Mario Kart 8 Deluxe one-hour Grand Prix soak with the fan at 100% on the planned route](shots/mk8d-np168b-p99g-mk8-fan100-1h-soak-full-route.png)

| Window | fps | 1v | p90 ms | p95 ms | p99 ms | CPU / AP °C |
|---|---:|---:|---:|---:|---:|---:|
| Q1 (0–15 min) | 58.43 | 97.58% | 16.67 | 16.68 | 33.32 | 97.3 / 59.5 |
| Q2 (15–30 min) | 58.06 | 97.15% | 16.67 | 16.68 | 33.33 | 96.5 / 59.9 |
| Q3 (30–45 min) | 59.11 | 98.90% | 16.67 | 16.68 | 33.31 | 95.9 / 59.6 |
| Q4 (45–60 min) | 58.70 | 98.13% | 16.67 | 16.68 | 33.32 | 96.0 / 59.9 |
| Special Cup, 4 races | 58.48 | 97.41% | 16.67 | 16.68 | 33.32 | |
| Lightning Cup, 4 races | 58.15 | 96.92% | 16.67 | 16.68 | 33.33 | |
| Triforce Cup, 4 races | 58.91 | 98.15% | 16.67 | 16.68 | 33.32 | |
| Bell Cup, 2 races and part of a 3rd | 59.40 | 99.03% | 16.67 | 16.68 | 16.82 | |
| Menus, results and loading | 58.04 | 98.73% | 16.67 | 16.68 | 33.32 | |
| **Whole hour** | **58.58** | **97.94%** | **16.671** | **16.679** | 33.32 | 96.4 / 59.7 |

**The hour passes in every minute.** p90 stayed within budget in **60 of 60 minutes** and p95 in 55. The
closest minutes were Grumble Volcano's two, each with 9.3% of frames late against the 10% that would
move p90 to a second refresh. Of the 210,863 frames, 206,527 took one refresh, 4,122 took two and 214
took three or more. The capture had no gaps, and nothing crashed. cpu7 averaged 2,387 MHz and AP
59.7 °C (peak 61.4 °C). The CPU still peaked at 102.3 °C.

| Track | fps | p90 ms | 1v | cpu7 MHz |
|---|---:|---:|---:|---:|
| Ribbon Road | 59.73 | 16.67 | 99.54% | 2,533 |
| Super Bell Subway (part) | 59.67 | 16.67 | 99.45% | 2,450 |
| Rainbow Road (SNES) | 59.62 | 16.67 | 99.36% | 2,467 |
| Tick-Tock Clock | 59.62 | 16.67 | 99.32% | 2,500 |
| Wario's Gold Mine | 59.50 | 16.67 | 99.13% | 2,403 |
| Ice Ice Outpost | 59.36 | 16.67 | 98.91% | 2,367 |
| Cloudtop Cruise | 59.13 | 16.67 | 98.52% | 2,571 |
| Piranha Plant Slide | 59.11 | 16.67 | 98.49% | 2,323 |
| Neo Bowser City | 58.84 | 16.67 | 98.15% | 2,483 |
| Rainbow Road (Special) | 58.83 | 16.67 | 98.00% | 2,162 |
| Rainbow Road (N64) | 58.59 | 16.67 | 97.64% | 2,189 |
| Bone-Dry Dunes | 58.09 | 16.67 | 96.73% | 2,219 |
| Bowser's Castle | 57.90 | 16.67 | 96.41% | 2,353 |
| Hyrule Circuit | 57.42 | 16.67 | 95.56% | 2,253 |
| Grumble Volcano | 55.81 | 16.68 | 92.83% | 2,045 |

Five hours of Grand Prix, side by side:

| Hour | Driver | Fan | Route | fps | 1v | Minutes with p90 in budget |
|---|---|---|---|---:|---:|---:|
| 1 | `5m` | Sport | Special, then Lightning ×3 | 56.33 | 93.93% | 45 ✗ |
| 2 | `p99g-mk8` | Sport | Special, Lightning, Triforce ×2 | 56.93 | 95.03% | 55 ✓ |
| 3 | `p99g-mk8` | Sport | Special, Lightning, Triforce, Bell | 56.82 | 94.82% | 53 ✗ |
| 4 | `p99g-mk8` | **Custom 100%** | Special, Lightning, Triforce ×2 | **58.66** | **98.08%** | **59 ✓** |
| 5 | `p99g-mk8` | **Custom 100%** | Special, Lightning, Triforce, Bell | **58.58** | **97.94%** | **60 ✓** |

Mario Kart 8 Deluxe passes its soak on Eden RP4 `np168b` with PanVK `p99g-mk8`, and it needs the fan at
100%. On Sport it sits on the line, with about one frame in twenty late once the CPU throttles.
With the fan at 100% that is one in fifty. The guide ships the `p99g-mk8` driver it was measured on,
although that driver tied `5m` in the Special Cup.
