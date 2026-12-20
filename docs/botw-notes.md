# Breath of the Wild on the RP4 Pro: everything tried so far

For installation and a short gameplay check, use the [step-by-step setup guide](setup.md) for the rp4-np168b kit ([np162 guide](botw-setup.md)).

**Status as of 2026-12-19: 30 of 30 fps at thermal steady state (`p90 33.33 ms`, `p95 33.34 ms`) at 720p (1.0x handheld), BotW v1.9.0, on promoted Eden RP4 `np168b` + PanVK `6g-afbc-h16-distinct-ta-p99e` (zero debug props).**
A one-hour playthrough from a cold start, on the same route and timeline as the previous release's hour ([route](botw-1h-route.md)), measured **29.65 fps (`p90 33.33 ms`, `p95 33.34 ms`, `96.60%` within two refreshes, 0 gaps)** against 27.72 fps, and 29.54 against 26.25 fps while AP was at or above 61 °C ([card](../shots/botw-np168b-p99e-1h-matched.png)). A continuous 15-minute Kakariko Road soak at AP `61.3 °C` measured **29.69 fps (`p90 33.33 ms`, `p95 33.34 ms`, `96.77%` within two refreshes, 0 gaps)**, and a pre-heated 120 s road run measured **29.85 fps (`p90 33.33 ms`, `p95 33.34 ms`, `98.21%`)**. Impa's gate measured **29.98 / 29.98 fps** and the Great Plateau forest **30.01 / 30.01 fps (`p99 33.36 / 33.34 ms`)**. The previous `np167` + `p99c` release held 30.01 fps over 60 s but fell to 26.29–26.50 fps (`p90 49.99 ms`) in the second half of a one-hour playthrough, once MediaTek's thermal policy began throttling the big core `cpu7` to 484–659 MHz ([results](../RESULTS.md#botw-thermal-steady-state-p90-30-fps-on-np168b-and-p99e-2026-12-19)).

> **Read this first: most of the "stuck at 20" analysis further down was measuring the wrong game version.**
> The Eden RP4 app wasn't applying updates, so every BotW number before 2026-12-11 is the base game v1.0.0.
> v1.0.0 uses a 36-bit address space, which forces Eden onto the Dynarmic JIT. From v1.6 on, BotW uses a 39-bit
> address space and runs natively (NCE). That's the biggest single change below. The sections after "How it got to
> 30" are kept as history for v1.0.0.

Raw numbers, traces and profiles are in [RESULTS.md](../RESULTS.md) and `results/`. The current per-game config is
[`configs/per-game-rp4/01007EF00011E000.ini`](../configs/per-game-rp4/01007EF00011E000.ini).

## How it got to 30 (2026-12-11 → 12-14)

| Step | Scene | fps |
|---|---|---|
| v1.0.0, uniform-buffer streaming (history below) | Shrine of Resurrection | 20 |
| **1. Applied update 1.9.0 and fixed its corrupt rendering** (+ present wait) | Shrine | 23 → 24 |
| **2. 1.9.0 runs natively (NCE)**: the CPU stops being the limit, the GPU becomes it | Shrine | (24, now GPU-bound) |
| **3. Render-pass switches from the other games + AFBC driver** | Shrine | 24 → ~29.3 |
| Moved to harder scenes: forest, then Kakariko's main road as the stress test | Kakariko road | ~25 |
| **4. Fewer redundant copies/uploads** (cube-map faces, upload ranges, draw copies) | Kakariko road | 25 → ~27.5 |
| **5. "Distinct" PanVK build**: vertex-shader constants in the fast uniform table | Kakariko road | ~27.8 (GPU 32.8 → 29.1 ms/frame) |
| **6. Read-back buffers in CPU-cached memory (`rp4_dl_cached`, np161/np162)** | Kakariko road | 27.8 → **29.8–29.96** (p99 49.99 ms) |
| **7. Lockless present + `desiredPresentTime` burst-immune VSync PLL + GPU-thread CPU opts (`np164`–`np167`)** | Kakariko / Gate / Forest | **30.01 fps** (`QueuePresent` p99 9.56 → 0.53 ms, 0 slips in 60 s) |
| **8. PanVK `distinct-ta-p99a` → `p99b` → `p99c`** (multi-core JM compute, proactive kbase drain, descriptor dedup, 93% safe `SKIP_CACHE_END`) | 60 s Kakariko soak / Gate / Forest | **30.01 fps, p99 33.34–33.35 ms** (`99.67%` on 2v, `−18 °C` combined thermal relief) |
| **9. Thermal-adaptive thread placement, GPU uniform gather and GPU-thread trims (PanVK `p99d` → `p99e`, Eden `np168b`)** | 15-minute hot Kakariko soak (AP 61.3 °C) | hot 120 s: 25.59 → **29.85 fps**; 15 min: **29.69 fps, p90 33.33 ms, p95 33.34 ms** (`96.77%` within two refreshes) |

**1. Update 1.9.0 and its corruption.** With the update applied, the world rendered as coloured ~16 px blocks.
- The cause: the G-buffer pass binds the same image to two colour slots and masks one of them off. On the Switch's
  immediate-mode GPU the masked slot is a no-op. On a tiler, both attachments write their tiles back and race, so
  each tile comes out new, stale, or torn (one write's AFBC header with the other's payload).
- v1.0.0 had the same bug. That's why its shrine always looked dark and hazy.
- The fix (`eden/rp4_rt_alias.h`) doesn't attach the masked duplicate slot. Upstream Eden has the same bug.
- Then `rp4_present_wait` took 23.0 → 24.0.

**2. NCE.** An in-process profile shows `Core::ArmNce::RunThread` with no Dynarmic frames. Guest cores are now only
~20 % busy. The limit moved to the host GPU (~44 ms of GPU work per frame, 163 render passes per frame).

**3. Render-pass switches** built earlier for Link's Awakening and SMB Wonder had never been tried on BotW while it was
CPU-bound. Each step's fps:
- `rp4_lazy_wfi`: keep the render pass open across guest wait-for-idle. 24.1 → 25.0.
- `rp4_lazy_clear` + `rp4_defer_clear`: clear when the pass begins instead of as a separate pass. → 26.1.
- `rp4_wfi_noevent` + `rp4_wfi_noquery`: drop no-op event and query sync at wait-for-idle. → 28.3.
- PanVK `6g-afbc-sc10-h16`: AFBC compression on storage-flagged targets, fewer end-of-job cache flushes and 16 tiler
  heaps. → ~29.3.

**4. Kakariko's main road** started at ~25. These got it to ~27.5:
- `rp4_cube_rt`: render matching cube-map faces directly instead of making ~60 redundant face copies per frame.
- Fixed Vulkan upload ranges (`rp4_upload_pages`).
- Draw-based image copies (`rp4_drawcopy`).
- `rp4_fence_only`.

**5. The Distinct driver** is a PanVK test build that promotes vertex-shader constants into the G77's fast uniform
table (FAU), with a distinct table per shader variant. It cut GPU work from 32.8 to 29.1 ms per frame, but fps only
rose to ~27.8. About 18 % of frames still missed the 33 ms slot, so something else was holding frames.

**6. Cached read-backs: the last 2 fps.**
- BotW reads five small images back to the CPU every frame. Eden asks for download memory that is both cached and
  coherent. PanVK on this GPU has no such type, so the allocator fell back to uncached write-combined memory, and
  every CPU read of a read-back went to DRAM.
- Eden's fence thread held the texture and buffer cache locks for ~74 ms of every second doing those reads, and the
  GPU thread stalled behind it.
- `rp4_dl_cached` allocates download staging from the cached, non-coherent type instead. Eden invalidates the CPU
  cache lines after the GPU finishes and before the first CPU read. New buffers are cleaned once at creation, so
  zero-filled dirty lines can't overwrite GPU data.
- Lock time dropped 74 → 17 ms/s. Frames over two refreshes went from 18–20 % to 4–7 %, and fps from 27.8 to 29.8–29.96.
- The two final changes need each other. The cached read-backs alone on the old driver gave only 27.6–27.7, because
  GPU work was still 32.7 ms per frame. Distinct alone gave 27.8. Together they give 30.

**Tried in this stretch with no gain** (details in RESULTS.md):
- Submitting fewer, larger batches (`flush_draws`, `lazy_flush`).
- Writing read-backs a frame late (np158). It fixed nothing, and skipping read-backs entirely hits 30 but the grass
  disappears.
- Letting vertex jobs skip waits on image downloads (np154/np157).
- A CPU-cached uniform ring + `wbfast` driver (np159): 27.1.
- Other vertex-constant policies.
- Pinning CPU clocks and RAM at their top steps.

## History: v1.0.0 analysis (2026-12-09 → 12-11)

Everything below was measured on the base game v1.0.0 (36-bit address space, so the Dynarmic JIT), Shrine of
Resurrection. It's kept because the Dynarmic arm64 changes and the uniform-streaming finding still apply. The
conclusions about NCE and the CPU limit do not apply to v1.6+.

## Setup

- **Device:** Retroid Pocket 4 Pro: Dimensity 1100 (4× A78 @ 2.6 GHz + 4× A55), Mali-G77 MC9 (JM, ~836 MHz),
  8 GB, Android 13, stock kernel, no root.
- **Emulator:** Eden v0.2.1. "Eden RP4" is our side-by-side fork (`dev.eden.eden_emulator.rp4`; changes in
  [eden/README.md](../eden/README.md)), currently build np35.
- **GPU driver:** PanVK (Mesa, kbase/JM) with our G77 patches. The global build is `rp4-g77-5m`
  ([panvk/README.md](../panvk/README.md)). Arm's stock driver is also available through our `stockpin` Vulkan shim.
- **Game:** BotW v1.6.0 + DLC 1. Title ID 01007EF00011E000.
- **Bench:** `harness/run_botw_bench.sh` boots with no save and makes 12 A presses through the Shrine of Resurrection
  wake-up. It then walks for 20 s and measures with SurfaceFlinger present timestamps (`bench.py`). Runs alternate
  A/B, two rounds minimum.
- **Config at the time:** Eden RP4 + per-game `rp4_ubo_stream=true` + PanVK `5m`
  (`configs/per-game-rp4/01007EF00011E000.ini`).

## Results

| Config | fps | Frame p50 | Notes |
|---|---|---|---|
| Official Eden, stock Arm driver (pin-2) | 12.7 | 83 ms | |
| Official Eden, PanVK `5m` | 17.05 | 67 ms | starting point on our driver |
| Official Eden, PanVK `6a` | 16.3 | 67 ms | |
| PanVK `5m` at 0.5x (diagnostic) | 18.7 | 50 ms | lower resolution barely helps |
| **Eden RP4 + uniform-buffer streaming (`rp4_ubo_stream`)** | **20.0–20.1** | **50 ms** | **adopted** |
| + PanVK `6e-afbc-sc10` (AFBC on storage targets) | 20.2–20.4 | 50 ms | GPU −3 ms/frame, same cadence |
| + `cpu_accuracy=Unsafe` with our local exclusive monitor | 20.5 | 50 ms | same cadence |
| + `swap_cap=2` (override the game's swap interval) | 22.2 | 43 ms (uneven, 28–60) | not adopted, see below |

## What moved it: uniform-buffer streaming (15.6 → 20)

The PanVK atom trace showed ~400 render passes per guest frame. Fragment work sat behind ~10 300 in-order
`BufferCacheRuntime::CopyBuffer` uploads per 3 s. Each was barriered, so it waited on the previous pass and the next
pass waited on it.

That works out to ~3 900/s small (~4 KB) uploads of guest pages the CPU had written. Eden only *streams* uniform buffers
up to 4 KB, and only while the uniform-cache hit rate is under 98 %. Everything else takes the cached path, which
re-uploads dirty pages in order.

- **Change:** Eden RP4 np7/np8. `debug.eden.ubo_skip=<bytes>`, or per-game `rp4_ubo_stream` (= 64 KiB, the Maxwell
  maximum), always streams UBOs up to that size.
- **Effect:** in-order uploads dropped from 7 800 to 1 300 per 2 s, and the GPU-side dependency chain mostly went
  away. 15.6 → 20.0.
- **Side effects elsewhere:** no gain on Link's Awakening, and worse on the Paper Mario castle (24.7 → 21.1). So it's
  BotW-only.

## Why it's stuck at 20

**1. The game chooses 20 fps itself.** BotW queues every frame with **swap interval 3** (we confirmed it with
present-pacing markers in the Eden trace). It only picks interval 2 (30 fps) when a frame's work fits in 33 ms.

**2. Two serial stages sit above 33 ms per frame:**

| Stage | Busy per 50 ms frame |
|---|---|
| Busiest guest CPU core (Dynarmic JIT) | ~34 ms |
| Eden's GPU thread (command processing) | ~35 ms (38–41 ms when uncapped) |
| VulkanWorker (PanVK recording) | ~25 ms |
| GPU | ~37–39 ms (74–84 % busy) |

All four have to fit under ~33 ms before the game switches to interval 2.

**3. The GPU thread profile is diffuse** (np35, 2 006 samples, `results/prof-botw-np35.txt`):

- `DmaPusher::Step` accounts for 54 % inclusive, and `GraphicsPipeline::Configure` for 44 % (through
  `HLE_DrawIndexedIndirect::Fallback`, which is just the ordinary direct-draw path).
- Uniform-buffer binds take 14 %: `BindHostGraphicsUniformBuffer` 11 %, mostly memcpy of guest UBO data, plus
  `ReadBlockUnsafe` 7 %.
- Vertex/index binds take 11.5 %, `CurrentGraphicsPipeline` 5.5 %, and texture-view fill 4.9 %.
- Self time: libc 26 % (memcpy 7 %, mutex ~5 %, allocation ~2 %), `DmaPusher` parsing ~7 %, and a long tail under 2 %.
- No single hot spot: reaching 30 means ~20 % off Eden's whole per-draw path.

**4. It has to run on the JIT, not native code.** BotW is a 64-bit program, but it uses a **36-bit address space**.
Eden only allows NCE (native execution) for 39-bit programs, so BotW runs on Dynarmic's arm64 backend. Guest cores
spend 67–78 % of their time in JIT code.

## Tried, no fps gain

**Emulator settings and Eden RP4 switches**
- `rp4_wfi_noevent` (skips the no-op event pair at guest wait-for-idle; helped SMB Wonder, Pokémon BD and Kirby):
  14.99 → 15.67 alone, and +0.1 on top of streaming.
- `rp4_lazy_clear` (clear on render-pass begin): +0.1.
- `rp4_cubo_stream` (compute UBO streaming): no change.
- `debug.mesa.panvk.ubo.push=0` (turns off our driver's set-0 UBO push): +0.3, within noise. With streaming, each
  draw's UBO sits at a new address, so the push's copy cache never hits. ~30 % of VulkanWorker's
  `prepare_push_uniforms` time is memcpy from write-combined memory.
- `fast_gpu_time` 1 / 2: 20.95 / 20.38. The game still picks interval 3.
- `cpu_accuracy=Unsafe` on stock Eden: no change, because the arm64 backend never implemented
  `Unsafe_IgnoreGlobalMonitor`. With our np17 monitor it's +0.3.
- Transfer variants `copy_vtxonly` / `xfer.nofrag`: no change (15.6).

**Dynarmic arm64 backend (np16/np17, kept on)**
- **Fast-dispatch cache** in front of `AddressSpace::GetOrEmit`. The arm64 backend had none, so every indirect branch
  did an `unordered_dense` lookup costing ~9 % of the busiest core. Now 1.1 %.
- **Per-core local exclusive monitor + host CAS** under Unsafe, replacing the global spin lock (~8 %).
- Result: guest cores −5–8 % CPU, fps unchanged (20.1–20.3). The cut doesn't get the frame under 2 vsyncs.

**NCE for the 36-bit layout (np18–np21, experiment, off)**
- Enabling NCE as-is: the program fails to load (code address past the 36-bit end). NCE shifts guest memory by a host
  reservation of ≥ 64 GiB, which only fits the 39-bit layout.
- Forcing the 39-bit layout: the game jumps to address 0 within a second, on NCE and on Dynarmic alike, so the layout
  is the problem, not NCE. Keeping code at the 36-bit base (0x800'0000) gets further, then the game panics on unmapped
  accesses just past its modules.
- Doing it properly would mean NCE support for the 36-bit layout at host addresses under 64 GiB. On Android that
  collides with ART's heap at 0x12c0'0000–0x32c0'0000 and boot images around 0x70c0'0000, which sit inside the guest's
  128 MiB–2 GiB code/stack region. Not attempted.

**Presentation path (np31–np33)**
- `hwc_early` (release the composited buffer right after composite instead of holding it for `swap_interval`
  vsyncs): the release works, but `DequeueBuffer` still waits ~37 ms because the game asked for interval 3. No gain.
- `swap_cap=2` (clamp guest swap intervals 2–4 to 2): **22.15**, with the Dequeue wait gone. Pacing is uneven, though
  (28–60 ms), and it overrides the interval the game asked for, so game time may run fast. **Not adopted.** It is
  useful as a probe: it exposes the GPU thread's real throughput limit (~38–41 ms per frame).
- `swap_cap=2` at 0.5x: 23.3 (GPU 74 %). So it's barely resolution-bound.

**GPU driver**
- PanVK `6e-afbc-sc10`, the build that helped Link's Awakening (AFBC on storage-flagged targets + skipping end-of-job
  cache flushes): GPU −3 ms per frame (40 → 37) and identical rendering, but every frame still takes 3 vsyncs.
- Stock Arm driver (`stockpin`): 12.7, much worse. The pin-4 variant didn't reach gameplay.

## Ideas not yet tried

- **Cut Eden's per-draw CPU path by ~20 %** (the GPU thread is the binding stage): cheaper uniform-buffer binds
  (avoid memcpy of unchanged guest UBO data), fewer buffer-cache lookups and lock round-trips per draw, and cheaper
  `GraphicsPipeline::Configure` state diffing. It's diffuse, so it's likely a multi-day project with uncertain payoff.
- **Overlap the GPU thread with guest cores better.** Every stage is ~34–39 ms, and they're serial within a frame.
- **NCE for 36-bit address spaces on Android**: the biggest guest-CPU win, but a large memory-layout change (see above).
- A frame-pacing approach that gets interval 2 without changing game time: a better-behaved version of `swap_cap`.
- GPU side: ~37–39 ms per frame also needs ~15 % off before 30 is reachable, so driver work is needed in addition to
  CPU work, not instead of it.
