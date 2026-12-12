# neon-botw notes: BotW update 1.9.0 corruption + 20 → 30 fps (2026-12-11)

Working notes of the `neon-botw` research agent. Device lock label `neon-botw`. Nothing here is committed.

## Setup used
- Private Eden worktree: `~/Developer/eden-rp4-neon-botw` (detached at `b709b8655` + the shared tree's uncommitted
  fork changes as of 2026-12-11 16:25, i.e. the np43-equivalent source). The shared tree was not modified.
- Helper scripts (scratchpad, not in the repo): `upd.py on|off` edits only BotW's `[DisabledAddOns]` entry in
  Eden RP4's `config.ini`; `withdev.sh` wraps one batch in the device lock and always re-disables the update,
  restores `stay_on_while_plugged_in 0` and releases the lock.
- Bench: `harness/run_botw_bench.sh` (Shrine of Resurrection walk), screenshots in `shots/nb-*.png`.

## Log of runs

| run | build / config | fps | picture |
|---|---|---|---|
| `nb-190-valid` | np35, 1.9.0, `5m`, Vulkan validation layer on (`Renderer.debug=true`) | 5.93 (validation overhead) | colored blocks (fewer than usual) |
| `nb-190-fgt2` | np35, 1.9.0, `5m`, `fast_gpu_time=2` (GPU clock ÷512) | 21.31 (GPU 80 %) | colored blocks, as bad as ever. So the corruption isn't the game lowering its resolution because the emulated GPU clock says it's slow |
| `nb-100-base` | np35, v1.0.0 (update disabled), live config | 20.15 (GPU 79.7 %) | clean (today's baseline) |

### Validation layer findings (1.9.0, np35 + PanVK `5m`)
Unique VUIDs in the whole run (layer caps each at 10 reports):
- `VUID-vkCmdDrawIndexed-None-06479` / `VUID-vkCmdDispatch-None-06479`: a `VK_FORMAT_R16_UNORM` image view is
  sampled **with depth comparison** (`fs_tex2_20`, and `cs_tex2_80` in a compute shader). The game samples its
  shadow map through an R16 colour alias with a compare sampler.
- BotW 1.9.0 runs **guest compute shaders** (8 `CreateComputePipeline` lines, `vkCmdDispatch` in the frame).
- `VUID-RuntimeSpirv-x-06432/06429`: one of Eden's own compute shaders has `LocalSize x = 1024`, device limit 512
  (created right after device creation, before any guest pipeline).
- `VUID-vkCmdResetQueryPool-renderpass`, `VUID-VkDescriptorBufferInfo-buffer-02999` (null buffer with range 0),
  `VUID-vkCmdBindPipeline-pipelineBindPoint-04881` (provoking vertex mode differs inside a pass): Eden-generic.
- No error about image views, mutable formats or usage flags: the RGBA8 ↔ R11G11B10F views are valid Vulkan.

### Incident: device left on a non-np35 APK for one neon-la batch (2026-12-11 ~16:50–17:1x)
My batch 3 installed the diagnostics build `nb1-diag` and tried to put np35 back with `adb install -r`. That failed
with `INSTALL_FAILED_VERSION_DOWNGRADE` (Eden's versionCode is build-time based, so any older APK is a downgrade),
and the script released the lock anyway. The `neon-la` agent's `la-trace` batch (lock stamp 1797026276) therefore ran
on **`nb1-diag`**, not np35. `nb1-diag` is the shared tree's source as of 16:25 (np35 + the np36–np43 switches, all
default off) plus my `debug.eden.diag` / `debug.eden.csdump` hooks (both off; one atomic load per texture-cache
event). It should perform like np35, but that LA batch is formally not an np35 measurement. Fix: np35 re-installed
with `adb install -r -d` under the lock right after that batch; my scripts now use `-d` and check the result.

## Root cause of the update corruption (found 2026-12-11 ~17:35): duplicate colour render targets on a tiler

**What the game does.** In its G-buffer pass BotW binds the same surface to two colour render target slots, twice:
slot 1 and slot 2 are the same RGBA8_SRGB image (albedo), slot 3 and slot 4 the same RGBA8 image (normals/material).
Same GPU address, size, format, layer (`rt_control` count 6, identity map). The colour masks are `F F 0 F 0 F`: the
second slot of each pair is masked off, and the fragment shaders only write outputs 0, 1, 3 (and 5). On the Switch's
immediate-mode GPU, and on desktop GPUs, the masked slot is a no-op.

**Why Mali breaks.** Eden builds a Vulkan framebuffer with the same image view in two attachments. A tile-based GPU
keeps one tile buffer per attachment: it loads each from the image and writes each back when the tile is done. The
masked slot's tile buffer holds the stale content (the cleared image) and its write-back races with the real one. Per
16×16 tile the result is the new content, the stale content, or (AFBC: header from one write, payload from the
other) garbage. That's the three looks seen so far: coloured 16 px blocks on PanVK with AFBC, fine grain with
`noafbc` or the stock Mali driver, and "varies from run to run".

**v1.0.0 was never clean either.** It binds the targets the same way (same masks). There the stale copy wins on
almost every tile: its albedo and normals G-buffers are all black apart from a handful of tiles. That is the "dark
and hazy" shrine with Link as a silhouette that every earlier BotW screenshot shows. The update only changes the
timing of the race (G-buffer slot 0 is RG8 in v1.0.0 and RGBA8 in 1.9.0), so the loss becomes visible noise.

**Evidence** (diagnostics build `nb2-diag`: `debug.eden.diag=<frames>` logs every render target bind with addresses,
masks and shader outputs; `debug.eden.dump=1` writes every GPU-modified image to `files/rp4-dump/`):
- 1.9.0 frame, G-buffer pass: `c0=#262 RGBA8 | c1=#1020 RGBA8s | c2=#1020 | c3=#263 RGBA8 | c4=#263 | c5=#1018
  R11G11B10F | z=#1019 D32F`, 1,971 draws with `out 0,1,3 mask ff0f0f00`. v1.0.0: the same with `c0` RG8, 1152×648.
- Image dumps after that frame: 1.9.0 `#1020` and `#263` are a checkerboard of valid, black and noise tiles, while
  `#262` (bound once) is clean. v1.0.0 `#607` / `#606` (the same two roles) are black except 2 and 5 tiles.
- With the fix both images are complete (albedo with Link's skin and the wall carvings, full normals).

Earlier explanations that this replaces: the RGBA8 ↔ R11G11B10F reinterpreting views (v1.0.0 makes them too, and
they are valid Vulkan), AFBC as the cause (it only changes how the torn tiles look), dynamic resolution, compute
shaders (the 11 guest compute shaders are a particle system writing SSBOs only).

## Fix: leave the masked-off duplicate unbound (`results/neon-botw-rt-alias.patch`)
Eden change, 4 files, ~45 lines (`src/video_core/rp4_rt_alias.h` new; `texture_cache.h`, `texture_cache_base.h`,
`fixed_pipeline_state.cpp`):
- `AliasedRenderTargetDropMask(regs)`: for two colour slots with identical surface state (address, format, size,
  layer, depth), the slot whose colour mask is 0 is dropped. If both are written nothing changes. For a clear, only
  the cleared slot counts as written.
- Texture cache: a dropped slot gets no image view, so the framebuffer has one attachment per image. The lookup
  is redone when the answer changes (masks are per-draw state).
- Pipeline key: a dropped slot's format is NONE, so the pipeline's render pass matches the framebuffer's.
- `debug.eden.rtalias=0` turns it off (A/B on the same APK).
It only acts when a game binds one surface to two slots, so other games are untouched unless they do the same.
The first boot after the change compiles the G-buffer pipelines again (their render pass changed).

Test build: `nb3-rtalias` (scratchpad `apk/nb3-rtalias.apk`; = the shared tree's source of 16:25 + this fix + my
default-off diagnostics). np35 was re-installed after each batch (`versionCode 34538652` checked).

| run (Eden `nb3-rtalias`, PanVK `5m`, live per-game config) | fps | p50 / p99 ms | GPU | picture |
|---|---|---|---|---|
| `nb3-190-fix`: update 1.9.0, fix on | 23.10 | 49.97 / 66.65 | 80.0 % | **correct**: lit shrine, Link's skin, wall carvings, orange lights, blue pedestals; no blocks (`shots/nb3-190-fix-{pre,end}.png`) |
| `nb3-100-fix`: v1.0.0, fix on | 20.09 | 49.98 / 66.65 | 78.3 % | **correct**, no longer the dark silhouette (`shots/nb3-100-fix-end.png`) |
| `nb3-190-ctl`: update 1.9.0, **same APK, `debug.eden.rtalias=0`** (fix off) | 22.64 | 49.98 / 66.65 | 80.6 % | coloured blocks again (`shots/nb3-190-ctl-end.png`): the fix is what removes them |
| `nb3-190-fix2`: update 1.9.0, fix on (repeat, new boot) | 22.92 | 49.98 / 66.65 | 77.6 % | correct, same as the first run (`shots/nb3-190-fix2-end.png`) |

So: 3 boots with the fix (2 × 1.9.0, 1 × v1.0.0) all render correctly; 1 boot of the same APK with the fix off is
corrupt, like np35 (22.73 fps, blocks). The fix doesn't change fps by itself (22.9–23.1 vs 22.6–22.7).

Notes for whoever adopts it:
- With the fix the game renders 1.9.0 at 1024×576 in the logged frame (its own dynamic resolution; the corrupt
  runs logged 1280×720). The game lowers resolution because its frame is over budget, see the fps section.
- Not tested on other games (my scope is BotW). The rule only fires when two colour slots hold the same surface
  and one is masked off; `debug.eden.rtalias=0` gives an A/B on any game.
- The same bug is in upstream Eden (official app + stock Mali driver shows the grain), and any tile-based GPU is
  exposed to it, so the patch is a candidate to send upstream.
- A driver-side variant is possible (PanVK: treat a later attachment that views the same image subresource and
  is never written in the pass as absent), which would need no APK change. Not built: the Docker daemon with the
  PanVK tree wasn't running, and the Eden fix also covers the stock driver.

## 20 → 30 fps: where the frame goes with the fix (update 1.9.0, `nb3-rtalias`, PanVK `5m`)
- `nb3-190-trace` (frame trace, no profiler): **22.94 fps**, p50 49.98 ms, GPU 80.3 %. Average frame 43.6 ms, so
  about 40 % of frames already take 2 vsyncs (33 ms) and 60 % take 3 (50 ms): the game sits just above the 33 ms
  budget. It also lowers its own render resolution (1024×576 in about half the frames, 1280×720 in the rest).
- Per frame: ~3,700–4,600 draws, **163 host render passes**, 100 M attachment pixels loaded at pass begins
  (109 full 720p screens). Why passes end (`tools/edentrace/renderpasses.py`): 99.8 guest fragment barriers
  (`Maxwell3D::CallMethod` → `RasterizerVulkan::FragmentBarrier`), 33.5 framebuffer switches, 7.1 "other" (command
  buffer submits), ~16 render-target reads/uploads/copies.
- The G-buffer pass (4 colour + depth) is the biggest consumer: **6–8 host passes per frame**, 35 M of the 100 M
  loaded pixels. Roughly 4 of those splits per frame are fragment barriers and 3–5 are **Eden's draw-count
  flush**: on Android `RasterizerVulkan::FlushWork` submits the command buffer every 512 draws, which ends the
  render pass, and the tiler then stores and reloads all 5 attachments. BotW issues ~2,900 draws into that pass.
- `nb3-190-gpuprof` (per-pass GPU timestamps, inflated: 15.14 fps while profiling, 1280×720): summed pass time
  45.8 ms per frame; G-buffer framebuffer 8.4 passes = **12.4 ms** (1.47 ms each); 1280×720 ×2 passes 5.4 ms;
  shadow maps 720×720 4.0 ms; 640×360 ×2 3.5 ms; the many tiny passes (8×8 … 256×256) ~0.09 ms each.

GPU work per frame is ~35 ms (80 % of 43.6 ms) and the Eden GPU thread ~38 ms (earlier profile): both stages are a
little over the 33 ms the game needs to pick 30 fps.

### What limits the frame now (`tools/edentrace/analyze.py` on `nb3-190-trace`)
- Guest frames: 22.3/s, interval p50 42.8 ms, spread 36–60 ms (not locked to 33 or 50). The guest is never blocked on
  `DequeueBuffer` (0.02 ms); it waits for Eden's GPU thread the whole interval.
- The GPU thread does ~29.5 ms of work per frame and then **waits ~15 ms** (`RvComposite` → `AppletCapture` →
  `LayerWait` → `SemWait`, mean 15.1 ms, every frame) for the host GPU to finish the previous frame. So with the fix
  the chain is GPU-side: the host GPU needs ~44 ms to get through one frame's work (GPU load 80 %: ~35 ms busy plus
  gaps between dependent jobs), while Eden's own CPU work would fit in 33 ms with ~3 ms to spare.
- 30 fps therefore needs the host GPU's time per frame down by about a quarter (44 → 33 ms). The game answers GPU
  pressure by rendering at 1024×576 instead of 1280×720, so less GPU time per frame would first show up as a
  higher resolution, then as frame rate.

### Experiments (Eden `nb4-lazyflush` = nb3 + the switch below; update 1.9.0, fix on, same APK, alternating)
| run | fps | p50 / p99 ms | GPU | result |
|---|---|---|---|---|
| `nb4-190-lf0`: as is | 22.92 | 49.98 / 66.65 | 78.1 % | baseline |
| `nb4-190-lf1`: `debug.eden.lazy_flush=1` (the every-512-draws flush waits for the next fragment barrier, so the G-buffer pass isn't split by it) | **19.61** | 49.98 / 66.65 | 71.3 % | **worse, rejected.** GPU load drops, but the 2,900-draw G-buffer pass now reaches the GPU in one piece at its end, so the GPU idles first and finishes later. The mid-pass flushes cost GPU work but keep it fed |
