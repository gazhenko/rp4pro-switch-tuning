# Breath of the Wild on the RP4 Pro: everything tried so far

Status as of 2026-12-11: **20 fps of a 30 fps target**, at 720p (1.0x handheld). Up from 15.6–17 at the start.
Raw numbers, traces and profiles are in [RESULTS.md](../RESULTS.md) (sections "Breath of the Wild …") and `results/`.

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
- **Current config:** Eden RP4 + per-game `rp4_ubo_stream=true` + PanVK `5m`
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
