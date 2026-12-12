# Link's Awakening → 60 fps: working notes (device-lock label `neon-la`, 2026-12-11)

Goal: Mabe Village walk from ~57 to a steady 60 fps at 720p, no flashes/artifacts. Eden RP4 np35 (installed APK md5
`a4ae6599…` = `eden-rp4-np35.apk`), per-game PanVK `6g-afbc-sc10-h16`, async GPU emulation off. Bench: same route as
`harness/run_la_bench.sh` (my copy with counter/trace hooks lives in the session scratchpad; nothing in `harness/` changed).

## 1. Baseline (16:36–16:42)

| run | fps | p50 ms | p99 ms | GPU load | GPU clock |
|---|---|---|---|---|---|
| `neonla-base1` | 57.26 | 16.66 | 33.33 | 93.1 % | 836 MHz |
| `neonla-base2` | 57.26 | 16.66 | 33.33 | 90.7 % | 836 MHz |

Mali hardware counters during run 1 (`results/counters/neonla-base1.bin`, 9.8 s, 573 frames), per frame at 836 MHz:

| | per frame | share of wall time |
|---|---|---|
| GPU_ACTIVE | 15.75 ms | 90.2 % |
| JS0 (fragment slot) active | 13.64 ms | **78.1 %** |
| JS1 (vertex/tiler) active | 4.08 ms | 23.4 % |
| JS2 (compute) active | 0.41 ms | 2.4 % |
| JS0 / JS1 / JS2 jobs | 143 / 549 / 77 | |
| tiles shaded (FRAG_PTILES) | 114.9 k (≈ 32 full 720p screens incl. the 2048² shadow map) | |
| tiles skipped by transaction elimination | 162 | |

A frame is 17.46 ms; the fragment slot works 13.64 ms of it and is idle 3.8 ms. 60 fps needs the frame at 16.67 ms, so
either 0.8 ms less fragment work per frame or 0.8 ms less fragment-slot idle.

## 2. Where the frame goes (17:00 traces, np35, no props)

**Job-manager atom trace** (`results/atrace/neonla-at1/`, 3 s, PanVK `rp4.atrace`; that run benched 54.69 fps with
tracing on): per frame 52.8 fragment atoms, 52.8 vertex/tiler atoms, 7.1 compute atoms. Fragment slot over the 2990 ms
window: 2338 ms working (78 %), **531 ms (18 %) waiting for a dependency**, 121 ms (4 %) waiting for the CPU to submit.
The dependency waits are almost all "fragment job waits for its own vertex/tiler job", which in turn sits behind earlier
vertex/tiler jobs or a compute job (`vtc<-vtc<-…<-cmp` 118 ms, `vtc<-cmp<-frag…` ~120 ms, `vtc<-cmp<-cpu` 62 ms).
So the idle time in the fragment slot is job-chain latency, spread over ~11 gaps per frame of 0.2–0.5 ms each; there is
no single stall to remove.

**Eden frame trace** (`results/trace/neonla-tr1/`, 554 frames): 48.8 render passes per frame. Pass order of one frame
(size, attachments, clears; "clear-only" = the pass ends on the next framebuffer switch without a draw):

| # | pass | note |
|---|---|---|
| 0–3 | 4 × 1280×720, 1 attachment | **clear-only**: colour, depth, colour, depth, each on its own framebuffer |
| 4 | 2048×2048 depth | shadow map, clear + draws |
| 5, 6 | 512×288 depth, colour | **clear-only** |
| 7, 8 | 512×288 | depth clear + draws; then a 2-attachment pass without clear |
| 9, 10 | 512×288 colour, depth | **clear-only** |
| 11–16 | 1280×720 | depth pre-pass on the framebuffer cleared in #3 (loads the cleared depth), main scene passes |
| 17 | 1280×720 depth | **clear-only** |
| 18–43 | 1280×720 … 40×22 | depth clear + draws, then the downsample/blur chain |
| 44, 45 | 1280×720 | draws on the framebuffer cleared in #0 (loads the cleared colour), 2-attachment pass |
| 46 | 1920×1080 | final |

9 of the ~49 passes do nothing but clear one attachment (5 at 720p, 4 at 512×288). The game clears every target on its
own at the top of the frame and binds colour+depth together only later, so the existing lazy clear (which patches the
begin of the *open* pass) cannot merge them: each becomes a fragment job that writes the whole target, and the pass
that later draws to the target starts with LOAD and reads it all back in. In the older timestamp-profiled trace
(`results/trace/la-gpuprof27`) those clear-only passes were 1.29 ms of 20.5 ms summed pass time (6.3 %).

## 3. Change tried: deferred clears in Eden (`debug.eden.defer_clear` / per-game `rp4_defer_clear`)

Worktree `~/Developer/eden-rp4-neon-la` (shared tree's HEAD + its uncommitted np43 state; the shared tree itself is
untouched). Idea: when a full clear arrives for a framebuffer that is not the pass open right now, don't begin a pass.
The scheduler remembers (image, subresources, value); the next render pass that binds the same subresources over the
whole image takes it as `LOAD_OP_CLEAR`; any other use of the image (sampling, copy, blit, upload, download,
presentation, rescale) first writes it out with `vkCmdClearColorImage` / `vkCmdClearDepthStencilImage`; a newer clear of
the same subresources replaces it; image destruction drops it. Only plain cases are deferred: single-sample 2D render
target view of one mip level whose format equals the image's format (or its sRGB twin, with the value encoded by hand
for the image clear), clear covering the whole image, all colour channels / unmasked stencil, no resolution scaling.

### Incident: my APK stayed installed for ~35 s after a lock release (17:30:32–17:31:07)
My first APK batch put np35 back with `adb install -r`, which fails with `INSTALL_FAILED_VERSION_DOWNGRADE` (same trap
the BotW notes describe), and released the lock with `neonla-dc1` (md5 `6a232f3f…`) still installed. I noticed on the
batch's own md5 line, re-took the lock at once (nobody had taken it in between), installed np35 with `adb install -r -d`,
checked the md5 (`a4ae6599…`) and released. My batch script now installs with `-d`, compares the md5, and keeps the
lock if np35 is not back. Also, per `results/neon-botw-notes.md`, my 16:57–17:02 trace runs (`neonla-tr1`,
`neonla-at1`) ran on the other agent's `nb1-diag` build, not np35 (np35 + default-off switches); the pass sequence in
section 2 is from that build.

### 3a. Measurements (APK swaps under the lock, np35 put back and md5-checked after each batch)

Bench numbers are SurfaceFlinger frame intervals polled over adb. With the Mac under heavy build load some polls came
late and lost frame records, which shows up as fake "stalls" (gaps that are exact multiples of 16.67 ms while the GPU
counters show no idle period); `~/.la-sp/ft.py`-style "fps without >100 ms gaps" is used where that happened. Later
builds also log the emulator's own frame rate (`debug.eden.defer_clear_log=1` → `rp4 defer_clear: 300 ticks in … ms`).

| build | what | runs (fps) |
|---|---|---|
| `neonla-dc1` (17:20) | first version, feature off | 56.08, 56.82* |
| `neonla-dc1` | on — but only 3 of 13 clears/frame were deferred | 56.77*, 57.40* |
| `neonla-dc2` (17:42) | same + reason counters: off | 56.26, 56.38 |
| `neonla-dc2` | on (3 of 13) | 56.76, 55.18, 55.70 (traced) |
| `neonla-dc3` (17:57) | fixed: all 13 deferred; **on** | **57.82, 58.09** |
| `neonla-dc3` | off | 56.93, 54.60 |
| np35 (18:08) | stock, same session | 56.86 (a second run did not boot: first launch after the APK swap sat on a black screen) |

\* = without the fake stalls. Why only 3 of 13 at first: the texture cache reports `IsRescaling()` for rescalable render
targets even at 1x, and I had excluded "rescaling"; the fix tests `resolution_info.active` instead.

With all clears deferred, per frame (300-frame log): 13 clear calls → 10 new pending + 3 that just replace an older
pending clear of the same target (the game clears some targets twice without using them); 8.5 are taken as a later
pass's load-op clear, 1.5 are written out with an image clear because the target is sampled first; none mismatched.
Render passes per frame 48.8 → ~38.

Mali counters, per frame (10 s windows, frame count from the run's fps):

| run | fps | GPU active | JS0 (fragment) | JS1 | JS0/JS1/JS2 jobs | tiles | JS0 busy |
|---|---|---|---|---|---|---|---|
| np35 `neonla-np35-c2` | 56.86 | 16.41 ms | 14.28 ms | 4.16 ms | 147 / 586 / 78 | 117.7 k | 81.2 % |
| dc3 off1 | 56.93 | 16.35 | 14.08 | 4.28 | 146 / 598 / 80 | 118.2 k | 80.1 % |
| dc3 **on1** | 57.82 | 16.11 | **13.34** | 4.32 | **112** / 601 / 83 | **98.1 k** | 77.2 % |
| dc3 **on2** | 58.09 | 16.06 | **13.30** | 4.46 | **112** / 612 / 80 | **96.6 k** | 77.3 % |

So the change removes ~0.8 ms of fragment work, 34 fragment jobs and 20 k tiles per frame, but the frame only gets
~0.3 ms shorter: the fragment slot is now idle 23 % of the time. Fragment (13.3 ms) + vertex/tiler (4.3 ms) + compute
(0.4 ms) add up to 18.0 ms against 16.1 ms of GPU-active time, i.e. the slots overlap by less than 2 ms per frame.
The frame is limited by how little vertex/tiler work runs concurrently with fragment work, not by fragment work alone.

### 3b. Atom traces on the deferred-clear build (18:26, `results/atrace/neonla-dc3-at-{on,off}`, 3 s each)

| | defer on | defer off |
|---|---|---|
| in-app frame rate in the run (two 300-frame windows) | 59.86 / 58.06 | 57.99 / 56.67 |
| fragment atoms per second | 2700 | 3115 |
| fragment slot: working / waiting for dependencies / waiting for a submit | 2313 / 569 / 108 ms | 2334 / 547 / 102 ms |
| largest wait chain | `vtc<-cmp<-cpu` 189 ms (1.2 per frame, **1.08 ms each**) | `vtc<-vtc<-…<-cmp` 153 ms; `vtc<-cmp<-cpu` 69 ms (0.43 ms each) |

`tools/atrace/stacks.py` on the "on" trace (Eden call sites, with the unstripped library of that build): of the 569 ms of
fragment-slot dependency waits, 158 ms are blamed on the upload command buffer's `CopyBuffer` (the first job of every
submit), 150 ms on a pass's own vertex/tiler job, 107 ms on in-order buffer copies, 58 ms on guest compute dispatches,
56 ms on the query-result copies.

A one-frame timeline of the same trace (`~/.la-sp/tl.py`, kept in the session scratchpad) shows the shape of a frame:
one burst of ~94 atoms (the whole frame) reaches the kernel ~0.35 ms after the previous frame's last fragment job
finished; the fragment slot then waits for the upload copy (0.12 ms) and the shadow map's vertex/tiler job (0.77 ms)
before it has anything to do: **1.2 ms idle at the start of every frame**. With the clears deferred that gap got
longer, because the four clear-only 720p passes at the top of the frame used to fill it; that is why 0.8 ms less
fragment work bought only 0.3 ms of frame time.

### 3c. Two hypotheses checked and dropped (build `neonla-dc5`, `debug.eden.bounds_log=1`)

- *Layered framebuffers cause extra fragment jobs*: no. Every framebuffer of a frame has 1 layer (2048² ×1, 512×288
  ×2–3, 1280×720 ×11–12, 640×360 ×4, 320×180 ×7, 160×90 ×5, 80×45 ×3, 40×22 ×2, 1920×1080 ×1 passes per frame;
  19 Mpx of render area per frame). The Mali `JS0_JOBS` counter simply counts ~3 per fragment atom.
- *Passes cover more area than their draws use*: not measurable this way. Scissor ∩ viewport equals the render area in
  every pass. The last pass is 1920×1080 while the game presents the 1280×720 top-left crop of it
  (`rp4 present: image 1920x1080 … crop l0 t0 r1280 b720`); its 8160 tiles are 8.5 % of the frame's tiles, of which
  4560 are never shown. Not pursued (the pass is cleared full-size by the game; shrinking it is a guess about guest
  intent).

## 4. The real limit: frames are serialized behind `vkQueuePresentKHR` (found 18:40)

Eden frame trace of a gameplay stretch (`results/trace/neonla-dc2-on-tr`, CPU-side timeline with `~/.la-sp/etl.py`):
in **every** frame the worker thread's `vkQueueSubmit` calls (4 per frame, 0.7 ms in total) start 3–9 µs after the
present thread's `vkQueuePresentKHR` returns, and that call lasts 17.6–18.5 ms (traced run). Example:

```
1058.963 VulkanPresent B QueuePresent      (frame N)
1066.926 GPU           B GpuCmd            (guest pushes frame N+1; 47 passes recorded by 1072.3)
1077.376 VulkanPresent E QueuePresent
1077.379 VulkanWorker  B Submit            (frame N+1 reaches the driver only now)
```

Why: `Swapchain::Present` (`vk_swapchain.cpp`) takes `scheduler.submit_mutex` around `vkQueuePresentKHR`, and
`Scheduler::SubmitExecution` takes the same mutex for every `vkQueueSubmit`. On desktop drivers the present call
returns at once (the driver hands the compositor a fence). PanVK on a kbase job-manager GPU cannot export a fence for
unfinished atoms: `kbase_cpu_sync_export_sync_file()` (`panvk_physical_device.c`) waits for the GPU work to complete
and then returns a signalled fence, so `vkQueueSignalReleaseImageANDROID`, and with it `vkQueuePresentKHR`, blocks
until the presented frame has finished on the GPU. With the mutex held for that long, nothing of frame N+1 can be
submitted before frame N is completely done. The GPU therefore works on exactly one frame at a time: no vertex/tiler
work of frame N+1 overlaps the fragment work of frame N, the fragment slot idles at each frame start (section 3b),
and the frame period is "GPU time of one frame + turnaround" instead of being paced by vsync.

The same must hold for every title on this driver (any game whose GPU time per frame is near 16.7 ms / 33.3 ms).

### 4a. Earlier submits alone do nothing (`debug.eden.wfi_flush=N`, build `neonla-dc5`, 18:43–18:52)
Submitting the command buffer at guest wait-for-idle points once N draws are recorded (3.2 extra submits per frame at
N=32, 2.0 at N=96), all with deferred clears on:

| wfi_flush | fps | GPU active / JS0 per frame |
|---|---|---|
| 0 | 57.97 | 15.74 / 13.04 ms |
| 32 | 56.00 | 16.31 / 13.16 ms |
| 96 | 56.95 | 16.23 / 13.19 ms |

No gain, as expected once the mutex was understood: the extra submits queue up behind `submit_mutex` like the others.
