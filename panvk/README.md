# PanVK (Mesa, open Mali driver) for Eden on the RP4 Pro

Base: [zenithblue-oss/panvk-kbase-android](https://github.com/zenithblue-oss/panvk-kbase-android) @ cf70e02
(release 26.3.1, Mesa 5a07217f + 228-patch series, profile `g615-v11-csf` which includes `jm-v9` for the G77).

## Problem
Eden loads custom drivers through adrenotools, but its swapchain still goes through Android's system Vulkan
loader, which hands the driver gralloc buffers via `VkNativeBufferANDROID` (ANB). PanVK needs the vendor
gralloc mapper to read their layout, and on vendor API 30 an app cannot load it
(`mapper load failed` → `refusing guessed layout` → `VK_ERROR_INVALID_EXTERNAL_HANDLE`, Eden aborts).
The project's CPU-linear-probe fallback only covers PanVK's own WSI (driver-owned AHBs), not ANBs
(confirmed by disassembling the release .so: the probe is only reached from `vk_android_get_ahb_layout`;
the ANB path at `vk_android_get_anb_layout` calls the decoder directly).

## Fix: `0001-android-anb-swapchain-on-vendor-api-30.patch`
Four problems stood between PanVK and a working Eden swapchain on this device; all are fixed in the patch.

**1. Layout (mapper unavailable)**
- `u_gralloc_fallback_has_mapper()` exported from the fallback gralloc.
- No mapper → `GetSwapchainGrallocUsage{,2}ANDROID` add CPU-read-often usage, so Arm gralloc allocates
  linear (never AFBC with CPU usage).
- No mapper → `vk_android_get_anb_layout` accepts the ANB as `DRM_FORMAT_MOD_LINEAR`,
  `rowPitch = stride*4`, only for single-plane RGBA/RGBX/BGRA 8888 with CPU-read in its actual gralloc usage,
  stride ≥ width, dma-buf large enough. Logs `[P0A-V19-FULLPLANE] backend=anb-cpu-linear ... -> LINEAR|reason`.

**2. Memory import** — `vk_android_import_anb_memory` used `handle->data[0]`, which on the Arm/MediaTek
gralloc handle is not the dma-buf (`lseek` fails → `GetMemoryFdPropertiesKHR failed`). Now picks the first
handle fd with a non-zero `lseek` size (same rule as `panvk_android_find_dma_buf_fd`).

**3. Acquire (SIGSEGV in `vk_sync_create`)** — on kbase v9 the binary sync type can *import* sync files but
not export them, and the runtime only advertises SYNC_FD when both work, so `get_semaphore_sync_type()`
returned NULL and `vkAcquireImageANDROID`'s temporary SYNC_FD import dereferenced it. `ImportSemaphoreFdKHR`
/ `ImportFenceFdKHR` now fall back to any binary type with `import_sync_file` for temporary SYNC_FD imports.

**4. Release (`QueueSignalReleaseImageANDROID failed: -1000072003`, black screen)** — no sync-file export
means no release fence for SurfaceFlinger. Fallback when no binary type can export: submit the waits with a
VkFence, CPU-wait it, return fd -1. `debug.mesa.anb.release.mode` = 0 fence wait (default) / 1 queue idle /
2 no wait (measurement only; may tear). Measured: release wait costs ≈ nothing in Bowser's Fury.

`5i` (compiler fix): `bi_opt_push_ubo` no longer pushes UBO loads with constant offsets ≥ 64 KiB. Paper Mario: The
Origami King has a load at offset 0xe8000010; the rewrite loop indexed the 64 KiB per-block bitset with it and
segfaulted in `VkPipelineBuild`.

Runtime knobs (Android system properties, settable with `adb shell setprop`):
`debug.mesa.panvk.kbase.import.sync 0` disables the per-submit dma-buf clean (no measurable effect in BF).

## Performance patch for the Mali-G77: `0003-rp4-g77-perf-cumulative.patch`
`git diff` of the whole tree, so it includes 0001 and 0002. Build output: `Mesa-PanVK-26.3.1-rp4-g77-6w` (re-exported 2026-12-11; `6w` = `6l` plus the off-by-default MK8D diagnostics `6m`–`6w`; `6l` = `6k` plus five upstream Mesa compiler fixes, see "Upstream sync" below; `6k` = `6i`, Metroid Prime Remastered's per-game driver, plus the off-by-default `rtclamp` and `ftz` experiments; earlier exports were `6e`; the `rp4-g77-1` numbers below are for the earlier build). Results are in
`../RESULTS.md` ("Driver-level work on PanVK"): SM3DW 1-1 60.0 fps and Bowser's Fury 47.4 fps at 720p, vs
55.8 / 33.3 on the stock Arm driver.

| Change | Files | Knob (Android property; unset = rp4 default) |
|---|---|---|
| Set-0 UBO push: `bi_opt_push_ubo` enabled for PanVK (new `fau.pushable_ubo_table`), FAU words filled at draw time from a registry of app-mapped memory, GPU gather kernel `panlib_rp4_ubo_gather` for device-local buffers, FAU pad word marked constant | compiler `bi_opt_push_ubo.c`, `pan_compiler.h`, `bifrost_compile.c`; `panvk_vX_shader.c`, `panvk_vX_cmd_push_constant.c`, `panvk_device_memory.[ch]`, `jm/panvk_vX_cmd_draw.c`, `panvk_cmd_draw.h`, `libpan_copy.cl` | `debug.mesa.panvk.ubo.push` (default on) |
| Tiling jobs no longer chained on each other | `lib/pan_jc.h` | `debug.mesa.pan.no.tiler.chain` (default on) |
| AFBC kept on colour attachments that also carry STORAGE usage | `panvk_image.c` | `debug.mesa.panvk.afbc.storage` (default on up to `5z`; **off from `6a`**: it blacked out Paper Mario's lit scene) |
| Big-core pinning of Eden's emulation/render threads | `panvk_vX_device.c` | `debug.mesa.panvk.bigcore` hex mask (default `f0`, `0` = off) |
| JM scheduling: vertex/compute-only batches wait for earlier fragment work only after a barrier from fragment-side stages; occlusion-query availability written in the counting batch's fragment chain; query resets wait only for the fragment atom that last made the query available; event waits follow the `vkCmdSetEvent2` atom | `jm/panvk_vX_gpu_queue.c`, `jm/panvk_vX_cmd_buffer.c`, `jm/panvk_vX_cmd_query.c`, `jm/panvk_cmd_buffer.h`, `jm/panvk_queue.h`, `panvk_query_pool.h`, `panvk_vX_query_pool.c`, `lib/kmod/kbase_kmod.[ch]` | `debug.mesa.panvk.rp4.sched` (default on) |
| Compute chain on job slot 2: batches without a framebuffer run on JS2 (`BASE_JD_REQ_JOB_SLOT`, new `kbase_kmod_job_submit_dep_slot`); render passes follow it only after a compute/transfer-stage barrier; query resets get their own batch on the vertex chain | same | `debug.mesa.panvk.rp4.js2` (default on) |
| 4 tiler heaps instead of 2 (v9): a render pass's vertex/tiler job waits for the fragment job 4 passes back | `panvk_device.h`, `panvk_vX_device.c`, `jm/panvk_vX_cmd_buffer.c`, `jm/panvk_queue.h`, `jm/panvk_vX_gpu_queue.c` | `debug.mesa.panvk.rp4.heaps` (2–4, default 4) |
| Early-ZS mode from the fragment shader's `earlyzs_lut` (v9 draw descriptor) | `jm/panvk_vX_cmd_draw.c` | `debug.mesa.panvk.earlyzs.lut` (default on) |
| Submit path: semaphore waits joined on the GPU instead of waited on the CPU in `vkQueueSubmit()`; single-pass kbase atom allocation; fewer dependency-only atoms | `jm/panvk_vX_gpu_queue.c`, `lib/kmod/kbase_kmod.c` | part of `panvk.rp4.sched` |
| CPU profile of driver entry points and submit internals | `jm/panvk_cmd_buffer.h`, `jm/panvk_vX_gpu_queue.c`, `panvk_image.c`, `lib/kmod/kbase_kmod.c` | `debug.mesa.panvk.rp4.prof` (default off) |
| Constant 64-bit texture handles read straight from one aligned FAU slot instead of being copied into a register pair before every texture instruction (`va_lower_const64_pairs`, texture ops only) | compiler `valhall/va_lower_constants.c` | `debug.mesa.pan.const64.fau` (default on) |
| Occupancy experiment: spill fragment shaders with register demand ≤ 32+N down to 32 registers (faults; see RESULTS.md) | compiler `bi_ra.c` | `debug.mesa.pan.occ.spill` (default 0 = off) |
| Diagnostics: batch/barrier/scheduling stats, render-target log | `jm/panvk_vX_gpu_queue.c`, `jm/panvk_vX_cmd_buffer.c`, `jm/panvk_vX_cmd_query.c`, `panvk_image.c` | `panvk.batch.stats`, `panvk.image.log` (default off) |
| Compiler stderr to a file | `panvk_vX_device.c` | `debug.mesa.panvk.stderr` path |
| ADPF hint session, SCHED_IDLE spinners, no frag→frag dependency (experiments, no gain) | `panvk_vX_device.c`, `vk_android.[ch]`, `jm/panvk_vX_gpu_queue.c` | `panvk.adpf`, `panvk.cpu.spin`, `panvk.frag.nodep` (default off) |
| ION upload buffers uncached: HOST_COHERENT BOs without WB_MMAP come from ION with the cached flag off (write-combined CPU mapping), so they are no longer cleaned with `DMA_BUF_IOCTL_SYNC` on every `vkQueueSubmit()` (that clean was 21 % of Eden's `VulkanWorker` thread in Bowser's Fury) | `lib/kmod/kbase_kmod.c` | `debug.mesa.panvk.kbase.ion.uncached` (default on, `4z`) |
| UBO push reads each UBO's used span once with wide loads into a stack copy (the source is now write-combined memory, where each 4-byte read is a DRAM round trip) | `vulkan/panvk_vX_cmd_push_constant.c` | `debug.mesa.panvk.rp4.ubo.bulk` (default on, `5a`) |
| Batched job submission: atoms are queued and sent in one multi-atom `KBASE_IOCTL_JOB_SUBMIT` at the end of each `vkQueueSubmit()`, before any wait, and when the atom table fills (job ioctls 22 K/s → 1.3 K/s in SMB Wonder; +0.4 fps there) | `lib/kmod/kbase_kmod.[ch]`, `jm/panvk_vX_gpu_queue.c` | `debug.mesa.panvk.kbase.submit.batch` (default on, `5b`) |
| UBO push copy cache: the last copied range of each UBO address is kept in a 128-slot per-thread cache until the next queue submit, so ranges re-read by later draws (VS then FS, constant buffers bound across draws) skip the write-combined read (copies 220 K/s → 139 K/s; SMB Wonder 42.8 → 43.9) | `vulkan/panvk_vX_cmd_push_constant.c`, `panvk_device_memory.c`, `jm/panvk_vX_gpu_queue.c` | `debug.mesa.panvk.rp4.ubo.cache` (default on, `5d`) |
| Consecutive compute dispatches share one kernel atom: a direct dispatch recorded right after another (only barriers in between) reopens that dispatch's batch; a barrier in between becomes a cache-flush job (LS clean + invalidate, other caches invalidate) with the job-barrier bit, and the next job also has the barrier bit. Barriers that wait for fragment work still split. 62 % of SMB Wonder's dispatches merge (43.9 → 45.5) | `jm/panvk_vX_cmd_dispatch.c`, `jm/panvk_vX_cmd_buffer.c`, `jm/panvk_cmd_buffer.h` | `debug.mesa.panvk.rp4.cmp.merge` = max dispatches per batch (default 64, 0 = off, `5f`) |
| Occlusion-query begin without a zero write: reports are already zero after the GPU reset kernel, and host `vkResetQueryPool()` now zeroes them too, so `vkCmdBeginQuery()` only points the draws at the report. Before, each begin outside a render pass got a batch (kernel atom) of its own, ~30 per frame in SMB Wonder (45.5 → 46.5–46.9) | `jm/panvk_vX_cmd_query.c`, `panvk_vX_query_pool.c` | `debug.mesa.panvk.rp4.oq.nozero` (default on, `5g`) |
| Query resets without their own atom: Eden resets occlusion queries inside render passes, and each `vkCmdResetQueryPool()` used to close the render-pass batch (an extra fragment job) and add a reset batch. Now the clear goes into the open render-pass batch's vertex chain when none of the reset queries ended in that batch; outside a render pass it waits for the next `vkCmdBeginRendering()` batch. The batch's reset entries keep the submit-time wait on the fragment atom that last used those queries. Any other batch or the end of the command buffer sends pending resets the old way (SMB Wonder 46.9 → 48.3) | `jm/panvk_vX_cmd_query.c`, `jm/panvk_vX_cmd_buffer.c`, `jm/panvk_vX_cmd_draw.c`, `jm/panvk_cmd_buffer.h` | `debug.mesa.panvk.rp4.reset.defer` (default on, `5h`) |
| Render batch waits on the just-submitted compute atom directly: when a render pass's only extra wait is the newest compute-chain atom and that atom already follows the vertex chain (and, after a fragment barrier, every fragment atom), its vertex/tiler atom depends on it instead of on a dependency-only join atom, and drops the heap-reuse fragment dependency the compute atom already covers (SMB Wonder 49.9/50.0 → 50.6/50.8) | `jm/panvk_vX_gpu_queue.c`, `jm/panvk_queue.h` | `debug.mesa.panvk.rp4.cmpdirect` (default on, `5s`) |
| Diagnostic: kbase `SKIP_CACHE_START/END` per atom type (bitmask 1/2 fragment, 4/8 vertex-tiler, 16/32 compute start/end). Skipping start flushes corrupts rendering; end-only skip is worth ~0.5 fps | `lib/kmod/kbase_kmod.c` | `debug.mesa.panvk.rp4.skipcache` (default 0, `5p`) |
| Atom tracer: queue / send / completion time of every kbase atom for a window (helper thread polls the kbase fd), for `tools/atrace/analyze.py` | `lib/kmod/kbase_kmod.c` | `debug.mesa.panvk.rp4.atrace=<delay s>`, `.atrace.secs` (3), `.atrace.out` (`5q`) |
| Atom attribution: while the atom tracer runs, each submitted batch's job-chain addresses + opener call stack go to `<atrace.out>.stk`, and each queued atom's job-chain address is a `J` record; `tools/atrace/stacks.py` blames fragment-slot dependency waits on app call sites | `jm/panvk_vX_cmd_buffer.c`, `jm/panvk_vX_gpu_queue.c`, `lib/kmod/kbase_kmod.c` | with `debug.mesa.panvk.rp4.atrace` (`5y`) |
| Transfer-only barriers skip the fragment wait: a barrier whose first scope is transfer-only waits for earlier fragment jobs only if a transfer drew (`meta_gfx_start`) since the last fragment wait or the command buffer just began | `jm/panvk_vX_cmd_buffer.c`, `jm/panvk_cmd_buffer.h`, `panvk_vX_cmd_meta.c` | off by default; `debug.mesa.panvk.rp4.xfer.nofrag=1` (`5z`) |
| Dispatch call stacks: frame-pointer stacks of the first N dispatches that open their own atom, tagged with why they could not merge, for `tools/prof/symbolize.py` | `jm/panvk_vX_cmd_dispatch.c` | `debug.mesa.panvk.rp4.dstack=<n>`, `.dstack.delay` (100 s), `.dstack.out` (`5r`) |
| In-process sampling profiler: per-thread CPU-time timers, SIGPROF handler records pc/lr/frame-pointer chain; writes samples + `/proc/self/maps` for `tools/prof/symbolize.py` | `vulkan/panvk_vX_device.c` | `debug.mesa.panvk.prof=<thread prefixes>`, `.prof.delay`, `.prof.secs`, `.prof.us`, `.prof.out` (off by default) |
| Late UBO vectorize: a second UBO-only `nir_opt_load_store_vectorize` after the last optimize loop merges adjacent UBO loads the early pass saw in different blocks (LA fragment LS cycles −32 %, light-loop shaders 35 → 22; LA +0.5 fps). Also UBO is dropped from the vectorizer's robust modes (no effect on LA) | compiler `bifrost/bifrost_nir.c` | env `BIFROST_RP4_UBO_VEC2`, `BIFROST_RP4_UBO_VEC` (default on, `6e`) |
| Loop-invariant code motion for shaders: after GCM, `nir_opt_licm` hoists scalar ALU, constants and `load_ubo` that dominate the loop exit (GCM skips loops of 100+ instructions). The hoist happens in LA's light loop, but LA and the Paper Mario castle gain nothing (LA 51.9 vs 51.7; PM 10.40 vs 10.52) | compiler `bifrost/bifrost_nir.c` | env `BIFROST_RP4_LICM` (default on, `6c`) |
| Multi-workgroup transform feedback capture (v9 JM): direct geometry-shader draws whose captured outputs go to one stream run `panlib_xfb_gs_count` (one thread per GS slot, workgroup prefix sums), `panlib_xfb_gs_scan` (workgroup offsets, buffer offsets, queries) and `panlib_xfb_gs_emit` (one thread per slot) instead of the single-workgroup `panlib_xfb_capture`. No private arrays (an earlier version kept the per-stream walk state on the stack and faulted the GPU). Metroid Prime Remastered morph ball 31 → 52–55 fps | `libpan/draw_helper.cl`, `jm/panvk_vX_cmd_draw.c` | `debug.mesa.panvk.rp4.xfbmw` (0 = old single workgroup, 1 = count+scan fused via L2 atomics, 5 = three jobs, default; 2/3/4/6/7 are cost-bound modes with wrong output) |
| Fragment job bounds shrunk to the tile-aligned union of the pass's scissor boxes (single viewport, no CLEAR load, 1 sample) | `jm/panvk_cmd_buffer.h`, `jm/panvk_vX_cmd_draw.c`, `jm/panvk_vX_cmd_buffer.c` | `debug.mesa.panvk.rp4.dbox` (default 1 from `6i`; 2 also logs counts) |
| Experiment (MK8D white speckle, no fix): clamp fp32 fragment colour outputs to ±65504; mode 2 also turns NaN into 0 (tints MK8D's frame, so some outputs carry data) | `vulkan/panvk_vX_shader.c` | `debug.mesa.panvk.rp4.rtclamp` (default 0, `6j`) |
| Experiment (MK8D speckle, no fix): run shaders that don't request FTZ in FP32 flush-to-zero (DX11) mode instead of preserve | `vulkan/panvk_vX_shader.c` (`shader_ftz_mode`) | `debug.mesa.panvk.rp4.ftz` (default 0, `6k`) |
| Upstream backport (`6l`): G77 (v9 first gen) doesn't demote helper threads after ATEST, so pixels with zero coverage must be discarded explicitly (upstream `03bc0ff2b`, adapted to `gpu_id`) | `compiler/pan_nir_lower_fs_outputs.c` | `debug.mesa.pan.rp4.atest.discard` (default 1 = fix on) |
| Diagnostic (`6m`–`6o`): paint hash-selected or listed fragment shaders magenta, log every FS hash, or dump listed shaders' NIR (found MK8D's specular pass) | `vulkan/panvk_vX_shader.c` (`rp4_fsmark`) | `debug.mesa.panvk.rp4.fsmark.n/.k/.file/.dump/.mode` (off by default; `6p` adds target formats + blend to dumps, `6q` mode 2 = force LOD 0; `6u` mode 3/4 + `.fsmark.lodmax` = clamp/force cube LOD) |
| Diagnostic (`6t`–`6w`): image log also covers cube-compatible images; logs every cube image's layout, views and image/memory copies (`rp4 bccube`) | `vulkan/panvk_image.c`, `panvk_vX_image_view.c`, `panvk_vX_cmd_meta.c` | `debug.mesa.panvk.image.log=1` (off by default) |
| Debug: `PANVK_RP4_XFBLOG` (per-2 s transform feedback draw stats), `PANVK_RP4_XFBBUF` (each new XFB buffer range and per-GS capture parameters), `PANVK_RP4_NOXFB` (skip capture; wrong output); the failed-atom chain dump also prints the first job that had not completed | `jm/panvk_vX_cmd_draw.c`, `lib/kmod/kbase_kmod.c` | `debug.mesa.panvk.rp4.{xfblog,xfbbuf,noxfb}` |

The UBO push trusts that set-0 uniform buffers the app has host-mapped are written by the CPU before
the draw is recorded. That holds for Eden, which copies each guest constant buffer of 4 KB or less into a host-visible ring at bind time.
Buffers the CPU can't read are copied on the GPU, ahead of the draw. For other apps, set `debug.mesa.panvk.ubo.push 0`.

## Build
Docker (linux/amd64 Ubuntu 24.04, LLVM 18 + libclc + llvm-spirv, meson ≥ 1.6, NDK r28c):
`sh scripts/prepare-rc5-tree.sh --mesa <mesa>` (release-equivalent tree; `apply-patches.sh` alone misses
jm-v7-wip and fails on `gs_bo_pool`), `git apply` this patch, then `build-android.sh --profile g615-v11-csf
--api 29`. Package `libvulkan_panfrost.so` + `meta.json` as an adrenotools zip, push to
`Android/data/dev.eden.eden_emulator/files/gpu_drivers/`, set `[GpuDriver] driver_path` to it.

### Breath of the Wild on Eden RP4

For the 6g driver, apply the [cumulative 6g patch](0003-rp4-g77-perf-cumulative.patch)
to the release-equivalent tree. It includes the Android swapchain changes.
Apply the [BotW defaults](0004-botw-afbc-h16.patch) and include the
[three compiler changes](0005-compiler-base.patch) that were staged in
the build tree separately from the cumulative patch. Skip the compiler
patch if `git apply --reverse --check` shows those changes are already
present. They cover helper invocation tracking, lowering constant
powers and the Valhall optimizer's handling of variable source counts.
Set `MESA_GIT_SHA1_OVERRIDE=""` when running Ninja to match the original
build without an embedded Git revision or date. With the release tree
through jm-v7-wip 0175 and NDK r28c, I verified the resulting file
against the archived library, byte for byte.

The BotW defaults patch sets 16 tiler heaps and enables AFBC on storage-flagged render targets.
Leave the cache skip mask at zero. The previous mask of 10 produced visible
bands after sleep in the [Great Plateau tests](../RESULTS.md#botw-at-the-great-plateau-and-android-frame-pacing-2026-12-12).

Use a distinct zip and metadata name, `Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16`.
Eden can reuse an extracted driver when the filename stays the same.
Put the zip in `Android/data/dev.eden.eden_emulator.rp4/files/gpu_drivers/`
and choose it only in the [BotW profile](../configs/per-game-rp4/01007EF00011E000.ini).
The Android defaults and other profiles stay unchanged.
The tested library's SHA-256 is `c2f16229014a4257944727c9e349b2e5feda0d5dbc93c1aeee85a9d719fdebb4`.

Since 2026-12-14 the BotW profile uses the Distinct build instead,
`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct.zip`, together with
Eden np162's `rp4_dl_cached`. It is the BotW driver above with the
[separate stage modes](experiments/6g-ubo-stages.patch),
[Reuse](experiments/6g-idvs-reuse.patch), [Group](experiments/6g-group.patch)
and [Distinct](experiments/6g-distinct.patch) patches applied in that
order (see [Kakariko vertex shader tests on np130](#kakariko-vertex-shader-tests-on-np130)).
It promotes vertex and fragment constants by default and logs
`rp4: IDVS distinct stage mode 1` at startup. Library SHA-256
`2d8a97b4cbce13104e7e06c13d799d6152a3a6ec785fd27bed2cdc35ffa2dad8`; zip SHA-256
`0d084eb53a2f602d766d09f12ecdbf11f73f6ca716e6341979801b7054e0360d` as installed. The older zip stays in `gpu_drivers/`.

Since 2026-12-15 the [LEGO Horizon profile](../configs/per-game-rp4/010073C01AF34000.ini) uses the same Distinct
zip instead of the global `5m`, without `rp4_dl_cached`. In the prologue it measured 31.07 fps over five walks
against 27.61 over four on `5m`, with the bloom intact
([LEGO Horizon on the Distinct driver](../RESULTS.md#lego-horizon-on-the-distinct-driver-2026-12-15)).

### Kakariko driver experiments

Apply each experiment separately to the BotW driver above. Use a separate
driver filename and metadata, a temporary per-game profile and copies
of the Vulkan caches. Keep the working driver unchanged. Switch modes
with Eden stopped and check the mode in the process log on each launch.

* [Direct FAU writes](experiments/6g-fau.patch) use 32-bit stores for
  shader constants and uniform buffer values on the G77. The property
  `debug.mesa.panvk.rp4.fau` selects the ordinary path at 0 and the
  experimental path at 1 (default for this build). Run
  `python3 -I panvk/experiments/test_fau.py` from the repository root
  on a little-endian host with a C11 compiler and sanitizers.
  SHA-256 of the tested library is
  `6e3a3b719c30a1fc9b55ca7f6b40f9a9c4dc098477feb2cfa6e9a565e063b7b9`.
  See [Kakariko results](../RESULTS.md#kakariko-shader-constant-writes-2026-12-12).

* [Separate stage modes](experiments/6g-ubo-stages.patch) put the full
  uniform promotion mode in the shader cache key. In this build,
  `debug.mesa.panvk.ubo.push` selects off at 0, vertex and fragment
  at 1, or fragment only at 2 (default). Restart the app for each
  mode and verify the first populated table for each selected stage in
  the log. Clear the temporary property when done.
  SHA-256 of the tested library is
  `12a920e05995a66ce95fccccac8006a5b01794090adc19d101310b2e735b56d3`.
  See [Kakariko results](../RESULTS.md#kakariko-vertex-shader-constants-2026-12-12).

### Kakariko vertex shader tests on np130

Start from the BotW driver and apply [separate stage modes](experiments/6g-ubo-stages.patch)
first. The four patches below are cumulative. Each row shows the SHA-256
of the tested Android library after applying that patch and the preceding
ones. These builds default to vertex and fragment promotion. Keep each in
a separately named archive and select it only for the BotW test profile.
The original per-game archive uses fragment promotion alone.

| Step | What changes | Library SHA-256 |
|---|---|---|
| [Reuse](experiments/6g-idvs-reuse.patch) | Both parts of the vertex shader share a table. The varying program reuses a load only when the position program already put every component in the table. | `0ef87cd7037f662e25825b089a8f69b17e19d3e12dac6482dcaa00e50bef21c3` |
| [Group](experiments/6g-group.patch) | Build the list of reads for each buffer at compile time and again on cache load. At draw time, read each descriptor once and write the words into their original slots. | `f576d380f873de42ece9385f8da7d5cf98c779bd4e9005852428621b2f785a98` |
| [Distinct](experiments/6g-distinct.patch) | Let the varying program add missing words when the complete vector fits. Keep the slot numbers used by the position program. | `2d8a97b4cbce13104e7e06c13d799d6152a3a6ec785fd27bed2cdc35ffa2dad8` |
| [First buffer](experiments/6g-first.patch) | Promote vertex data only from descriptor 0 and leave all other vertex loads to the GPU. Fragment shaders still use all eligible descriptors. | `8892fc8e4ad71066e8dc09478e4b6c2e7506ef4e0c70e1f6b065bdb646b70caa` |

Reuse and Group generate the same shaders. Distinct and First buffer
each have a separate cache key. Starting with Group, the first reports
for both stages end with `grouped`. The CPU tests compile the
helpers from the patches under AddressSanitizer and UndefinedBehaviorSanitizer.

```sh
python3 -I panvk/experiments/test_idvs_reuse.py
python3 -I panvk/experiments/test_group.py
```

See the [Kakariko measurements](../RESULTS.md#kakariko-vertex-shader-tests-on-np130-2026-12-13).

### Choose vertex constant promotion by draw size

[Dual](experiments/6g-dual.patch) applies after First buffer above. The G77
build compiles two versions of the ordinary hardware vertex shader from the
same lowered shader and uses the existing descriptor and varying layouts.
One version reads uniforms on the GPU. The other lets the CPU put eligible
values from the first buffer in the fast access uniform table. The extra
shader slot has a new cache key. Both versions travel together in the
pipeline cache. The fragment policy stays the same.

At each direct draw the driver multiplies the vertex or index count by the
instance count using 64-bit arithmetic. Repeated indices count each time.
It selects the second version at or above the cutoff when that version has
values to promote. Indirect draws, generated draws, other stages, shaders
with memory writes and transform feedback shaders keep their original path.

The trial uses `debug.mesa.panvk.rp4.vcut` at startup. The default is 512.
Other choices are 128, 256, 1024, 2048, `off` and `all`. The last two select
the ordinary and promoted versions respectively for eligible nonempty draws.
Keep the test archive and cache separate, check the cutoff in the process
log and clear the temporary property after closing Eden. The SHA-256 of
the Android library is
`d61b11301de04142f986d647e6c797cfd855163f25be96674e58b3175900c77f`.

The measurement build reports cumulative counts per worker every 262,144
eligible draws. To compare workloads, record the device time in epoch
seconds immediately before and after a timed walk and capture the process's
MESA log in Android threadtime format. Supply the minimum timed duration
and device time zone. The [reader](experiments/dual_counts.py) uses the
part of the bracket that must fall inside the walk, excluding setup and
screenshots. It rejects missing reports and mixed workers. Word counts
describe the vertex table entries requested by the selected draws. They
do not measure bytes transferred from memory or unique vertices.

```sh
python3 -I panvk/experiments/test_dual.py
python3 -I panvk/experiments/test_dual_counts.py
python3 -I panvk/experiments/dual_counts.py LOG START STOP 20 America/New_York
```

See the [Kakariko comparison](../RESULTS.md#kakariko-vertex-constants-by-draw-size-2026-12-13).

### Look up GPU jobs by number

[Indexed JM slots](experiments/6g-slots.patch) changes the userspace job
table in the Android kbase backend. The Job Manager assigns each job an
8-bit number from 1 through 255. Each number now owns its matching slot.
An allocation checks candidate slots in the same rotation as before.
Completion events, release, waits and queries use a bounds-checked lookup.
The table still uses the same lock, serial numbers and waiter rules.
Reclaiming all completed jobs still scans the table. The change does
not affect shader compilation or the CSF submission path.

For the [Kakariko trial](../RESULTS.md#kakariko-uniform-cache-and-gpu-job-slots-2026-12-13)
apply this patch after Dual and use the default cutoff of 512. Keep the
archive and pipeline cache separate. Check for both `rp4: indexed JM atom slots`
and `rp4: vertex cutoff 512` in the game process log. The SHA-256 of the
tested library is
`926a48f9b697a258e45d0f772c1439b6000f3c326bd65fde78d7d91f7082c516`.

The host test builds both versions of the affected functions from the
patch under AddressSanitizer and UndefinedBehaviorSanitizer. It compares
the externally visible jobs after filling the table and after 50,000
operations, including completion failures, reuse and counter wrap.
The test uses simulated events and serial execution. Device checks still
matter for actual GPU completion and thread ordering.

### Compare uniform copies and submissions across games

Set `debug.mesa.panvk.rp4.prof` to `1` before starting a diagnostic run.
Capture the process MESA log in Android threadtime format and use the
same device clock, bracket and duration as for the draw counts above.
To test the uniform copy cache separately, set
`debug.mesa.panvk.rp4.ubo.cache` to `0` before a fresh launch. Restore
the previous property values after closing Eden. Use separate runs
without profiling to judge gameplay speed.

The [profiler reader](experiments/prof_intervals.py) pairs each uniform
report with its submission report from the same worker. The next pair
can come from another thread in the same process because these counters
are shared across threads. The reader averages
the reported rates by elapsed time over complete two-second intervals
inside gameplay. A rounded rate of zero can hide rare hits. An allocation
miss counts an attempt at a full table. The driver can reclaim completed
jobs without blocking. Batch and submit times overlap and include waits.

```sh
python3 -I panvk/experiments/test_slots.py
python3 -I panvk/experiments/test_prof_intervals.py
python3 -I panvk/experiments/prof_intervals.py LOG START STOP 20 America/New_York
```

### Sample vertex shaders per draw

[The sampling patch](experiments/6g-vs-sample.patch) applies after Dual
and is for diagnosis only. Each worker thread logs about one in 256
direct draws as an `rp4: vs sample` line in the process MESA log. A line
gives the number of colour targets, the vertex and instance counts, the
words the promoted version would take from the fast uniform table and
the compiler's statistics for both versions of the position and varying
shaders. The statistics describe compiled programs. They do not measure
executed GPU instructions. No addresses are logged. The SHA-256 of the
tested Android library is
`3061b140a48ca7103007a144a7e96fddc420fcefdedf21ddd13ee47bef47ad1c`.

Capture the log and the walk's start and stop times as for the draw
counts above. The [reader](experiments/vs_samples.py) summarizes the
samples inside the timed walk. `--check` compares them with the exact
per-worker counters from the same log and reports samples that came
from another worker. `--study` estimates cycles per input for each
cutoff and the fewest table words that could reach the same saving.

```sh
python3 -I panvk/experiments/test_vs_samples.py
python3 -I panvk/experiments/vs_samples.py LOG START STOP 20 America/New_York
python3 -I panvk/experiments/vs_samples.py LOG START STOP 20 America/New_York --check
python3 -I panvk/experiments/vs_samples.py LOG START STOP 20 America/New_York --study
```

See the [Kakariko samples](../RESULTS.md#kakariko-vertex-shader-samples-and-tiler-waits-2026-12-13).

### Keep a barrier's scope after slot 2 work

[Scope](experiments/6g-scope.patch) applies to the BotW driver alone, not on
top of the experiments above. It is a trial for Eden np157 and has not run
on the device. The tested library's SHA-256 is
`c976117bcbdc44f560e7fd4f4c036a666e47cfba49a8807db3d7e37aa84c48b1`. Without
the switch the driver orders jobs as the BotW driver does.

The driver runs compute work and copies on job slot 2. A barrier after such
work makes later render passes wait for it. When the barrier's second scope
has no vertex-side stage, only the fragment job has to wait and the vertex
job can run early (rule 6f). The BotW driver applies that only to a barrier
recorded straight into the batch of the pass. A barrier recorded between
batches, which is where an application's barriers after copies land, loses
its scope, and so does one at the end of a command buffer. The vertex job
then waits too.

`debug.mesa.panvk.rp4.cmpfrag2=1` (`PANVK_RP4_CMPFRAG2`) keeps the scope of
a barrier whose second scope is exactly the fragment shader, early and
late fragment test, color attachment output, compute shader and transfer
stages. The application uses this one mask to say that no vertex-side stage
depends on the work before the barrier. Other barriers without vertex-side
stages are treated as before: Eden records them after texture uploads,
which a vertex shader can still read.

| Where the wait travels | With the switch |
|---|---|
| A barrier recorded with no batch open | The next batch takes the wait with its scope |
| The end of a command buffer | The first batch of the next one takes it with its scope, if every barrier pending at an end since the last batch had the mask |
| A slot 2 batch in between | It passes the wait on with its scope, if the wait it passes on and any older one both have it |
| A render pass with such a wait and an older wait that includes vertex stages | The vertex job keeps the older wait and the fragment job takes the newer one |
| A batch with no vertex job that receives a wait including vertex stages | It passes the wait on to the next batch. In the BotW driver the wait ends there. |
| A framebuffer batch with no job at all | It passes its whole wait on. In the BotW driver the wait ends there. |

The process log has `rp4: compute wait scope kept 1` when the switch is
on. With `debug.mesa.panvk.batch.stats=1` the `rp4 sched:` line ends with
four counts per 4,096 batches: `cmp-on-frag` (passes whose vertex job ran
without the wait), and of those `with-carry` (an older wait was pending),
`forced` (the wait came from the end of a command buffer) and
`carried-only` (the pass had no wait of its own). Do not combine the switch
with `panvk.frag.nodep`, which removes the order between fragment jobs that
later passes rely on to follow the slot 2 job.

```sh
python3 -I panvk/experiments/test_scope.py
```

The test is a model of these rules written from the patched source, not a
build of it. It runs random command streams through the BotW driver's rules,
the patch and eleven deliberately wrong versions of the patch. See the
[review and checks](../RESULTS.md#np157-and-a-trial-driver-the-vertex-job-does-not-wait-for-a-download).

The trial driver has still not run on the device: on 2026-12-14 the bench
script dropped its profile options and the run's own check stopped it.

### Read cached uniforms without invalidating them

[wbfast](experiments/6g-wbfast.patch) applies after Distinct above, not
after First buffer. It is the driver half of a trial with Eden np159
(`debug.eden.ubo_cached=1`), which writes uniform data into a dedicated
buffer in CPU-cached, non-coherent memory and flushes the written range
before each submission. The tested library's SHA-256 is
`04856eb9afa10ff4e51c330b4521aaef4d42aabaa9710de55db76fdcfe809888`.

Vertex constant promotion reads every promoted word on the CPU while the
command is recorded. Eden's uniforms normally sit in write-combined memory,
where each read goes to DRAM. In cached memory the driver cleans and
invalidates each 64-byte line before reading it, in case the GPU wrote it.

`debug.mesa.panvk.rp4.wbfast=1` (`PANVK_RP4_WBFAST`) reads cached memory
the GPU cannot have written like write-combined memory: one bulk copy and
no invalidation. Each allocation records whether the GPU may write it.
That happens once an image is bound to it, or a buffer with any usage
besides transfer source, uniform, uniform texel, index, vertex or indirect,
or once a transfer or storage write to it is recorded. Imported and
exported allocations never count. Independently of the switch,
`vkFlushMappedMemoryRanges` now ends with a barrier that completes its
cache cleans, because the batched barrier at submit can run on another
thread. With the switch on, the log has `rp4: wbfast on` and
`rp4: wbfast first read from clean cached memory`.

### Metroid Prime Remastered on the Frigate

For a driver comparison, load a new Normal game in a verified empty slot.
Use a copy of the save directory and the same initial cache for each
launch. Wait for the visor and 99 energy on the Frigate Orpheon landing
pad. Leave the camera in its starting orientation. With the device
reserved and the thermal monitor active, run the following from the repo.
Set `PYTHON` to an interpreter with Pillow and use a fresh output path.

```sh
bash harness/bench_mpr_pad.sh mpr-trial /path/to/new-output
```

The [benchmark](../harness/bench_mpr_pad.sh) starts after manual menu
navigation. It checks the game ID and [HUD](../harness/mpr_frigate_hud.py),
enters ball mode and warms up with four circuits of the stick. It records
three 20-second rolls and a first-person control, with screenshots before
and after each. Check the ball, trail, background and motion by eye.
Keep the raw SurfaceFlinger captures private. The game stays open at the
end. The caller handles monitoring, closing Eden and restoring the save,
driver and shader cache.

The [Scan4 patch](experiments/6g-scan4.patch) applies directly to the
[Distinct build](#breath-of-the-wild-on-eden-rp4) (radix-4 prefix sum for
geometry capture, host-tested in `panvk/experiments/test_scan4.py`; built
as `8ed7beb0e64b04850293aa9d0b93f94d2201d9f8a865b6957251a7d0a5f6ccd7` but
superseded before device benchmarking by `distinct-ta` below).

#### Multi-core Valhall v9 JM compute task splitting (`distinct-ta`)

64-counter Mali-G77 captures on `Distinct` showed that Morph Ball spent
7.67 ms/frame on `JS2` (compute) with only 108.5 tasks/frame (0.94
effective cores out of 9) because Valhall v9 JM hardcoded
`task_axis = MALI_TASK_AXIS_Z, task_increment = 1` at all three
`COMPUTE_JOB` packing sites (`jm/panvk_vX_cmd_draw.c`,
`jm/panvk_vX_cmd_precomp.c`, `jm/panvk_vX_cmd_dispatch.c`), packing
every 1D/2D dispatch (`Z == 1`) onto a single shader core, and
`kbase_kmod.c` misdecoded `RAW_THREAD_FEATURES = 0x00048000` via
`>> 24` (`1` task/core instead of `4`).

The [v9 task-axis + GS-direct patch](experiments/6g-v9-taskaxis-gsdirect.patch)
applies cleanly (`--fuzz=0`) on top of the Distinct build and delivers
`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta.zip`
(archive SHA-256 `65469fb0512444e90bc323d75861b4565d5ae1a92f85217f5a76671e699489b5`,
`libvulkan_panfrost.so` SHA-256 `e4dfa60e18d28d194ca79f92c9e21ba62784697708679d7b548b112d122a4f90`):

- **`kbase_kmod.c`:** Queries kernel-decoded `KBASE_GPUPROP_MAX_TASK_QUEUE`
  and `KBASE_GPUPROP_MAX_REGISTERS` first, with JM/CSF-aware bitfield
  fallbacks (`[23:16]` / `[15:0]` on JM vs `[31:24]` / `[21:0]` on CSF)
  and `max_tasks_per_core` capped by `min(255, max_threads_per_core)`.
- **`PANVK_RP4_TASK_AXIS` (default `1`, `0` disables):** Ports CSF's
  `calculate_task_axis_and_increment()` to direct Valhall v9 JM compute
  jobs so 1D/2D workgroups spread across all 9 shader cores while
  respecting `pan_calc_workgroups_per_task()` WLS bounds and 14-bit
  `Task increment` (`[1, 16383]`). Indirect compute jobs and
  `PANLIB_XFB_GS_COUNT_SCAN` keep `(MALI_TASK_AXIS_Z, 1)`.
- **`rp4_wls_bar` (`jm/panvk_vX_cmd_dispatch.c`):** Inserts a `JM_BARRIER`
  when `PANVK_RP4_CMP_MERGE` merges two shared-memory (`wls_size > 0`)
  compute dispatches without a pipeline barrier so they cannot share
  `batch->tls` (`wls_base_pointer`) concurrently across cores.
- **`PANVK_RP4_GS_DIRECT` (default `1`, `0` disables):** Skips the
  redundant `panlib_fill_scalar` and indirect-patch barrier jobs for
  non-empty direct non-conditional GS draws whose output count is known
  on the CPU.

```sh
python3 -I panvk/experiments/test_v9_task_axis.py
python3 -I panvk/experiments/test_scan4.py
python3 -I harness/test_mpr_frigate_hud.py
```

`test_v9_task_axis.py` builds and runs an ASan/UBSan C test suite
covering JM/CSF `RAW_THREAD_FEATURES` decoding, 1D/2D/3D task-axis
splitting and WLS bounds, overflow-safe `GS_DIRECT` count math, and
8-thread atomic initialization stress. On the [Frigate landing pad](../RESULTS.md#metroid-prime-remastered-on-the-frigate-2026-12-15),
`distinct-ta` cut `JS2_ACTIVE` 4.5× (`7.67 → 1.70 ms/f`) and raised
Morph Ball from 52.92 fps (`6i`) / 55.24 fps (`Distinct`) to **59.97 fps**
across all three zero-prop rolls (1% low 59.93, p99 16.69 ms).

#### BotW p99 30 fps driver series (`distinct-ta-p99a` → `p99b` → `p99c`)

Three cumulative patches apply cleanly on top of `distinct-ta` (or apply the
combined [distinct-ta-to-p99c patch](experiments/6g-distinct-ta-to-p99c.patch),
20 files, +1975/−140) to eliminate kbase submission stalls, cut `VulkanWorker`
CPU time by 31%, and skip 93% of redundant end-of-atom L2 cache cleans safely:

- **[`6g-p99a.patch`](experiments/6g-p99a.patch)** (`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99a.zip`,
  zip SHA-256 `fd283114ffe2e9f14788428aef02b5a1168c57036a1ed0b3bef9386c6a87502c`,
  `.so` SHA-256 `b3c905acf5aea69b218088a8f2c8d6eb3daab94b99f2747c87456f8eba266338`):
  - **Proactive kbase harvest & batch drain (`PANVK_RP4_KBASE_DRAIN=16`, `0` disables):**
    non-blocking completion harvest before each queue submit; on atom-table exhaustion
    reclaims finished atoms before issuing `JOB_SUBMIT` and waits up to 1 ms until 16
    slots are free.
  - **56-bit serial-tagged atom handles:** fixes a recycled-atom-number ABA race on
    sync waits, releases, and dependencies when atom numbers wrap every 255 allocations
    (22/22 ASan/UBSan/TSan offline tests pass; 40k-atom stress bench cuts `JOB_SUBMIT`s
    20,707 → 3,319 and stalls 19,873 → 2,485 with 0 ABA errors).
  - Raises `PANVK_RP4_CMP_MERGE` default from 64 to 256 and enables zero-copy
    `PANVK_RP4_WBFAST=1` (with `util_post_flush_fence()`) for clean CPU-cached UBO rings.
- **[`6g-p99b.patch`](experiments/6g-p99b.patch)** (`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99b.zip`,
  zip SHA-256 `be687659c7b1e532598860518bb5da4b1aabbd4541f5291b946452f4546dfd6e`,
  `.so` SHA-256 `2ad7f5a45b9afdcd88b664d43e400eaca6e9a7864c99993498a0d5d18ca7fcdd`):
  - **Adaptive UBO cache bypass (`PANVK_RP4_UBO_CACHE_AUTO=1`):** bypasses `rp4_uc`
    for 32,768 lookups whenever hit rate falls below 32 / 2,048 (streamed uniforms hit
    0% in BotW), adds inline NEON `rp4_wc_copy16`, batches UBO stats per thread every
    4,096 ops, and adds a 4-entry per-thread generation-validated BO VA MRU cache
    (lookup `304 → 6.9 ns`).
  - **Per-command-buffer content-based descriptor deduplication + full-key blend cache:**
    avoids rebuilding identical blend, depth/stencil, driver sets, resource tables, and
    push descriptors on every draw (21/21 ASan/UBSan/TSan tests pass).
  - On BotW Kakariko Road: cut `VulkanWorker` CPU by **−31%** (`22.9 → 15.7 ms/f`),
    indirectly lowered Eden `GPU` thread CPU by **−25%** (`30.5 → 22.9 ms/f`) by
    freeing shared Cortex-A78 cluster/L3 contention, and dropped peak temperature by
    **−10.4 °C** (thermal margin for 60 s soak).
- **[`6g-p99c.patch`](experiments/6g-p99c.patch)** (`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99c.zip`,
  zip SHA-256 `0372dfaf064d4546faea9043428893234f054c335a0ff3144cc1504e2c99754f`,
  `.so` SHA-256 `4c05a9c8e8846034c001b59dcab83bdc8f810cc68208724627cc66f0a28abd26`,
  **promoted in BotW profile on 2026-12-18**):
  - **Safe submit-scoped `BASE_JD_REQ_SKIP_CACHE_END` (`PANVK_RP4_SMART_SKIPCACHE=1` /
    `debug.mesa.panvk.rp4.skipcache_smart`):** skips redundant end-of-atom L2 cleans on
    strictly interior vertex/tiler and fragment atoms within a submit (including
    in-pass occlusion-query batches where `rp4_frag_avail()` already emits a
    `MALI_JOB_TYPE_CACHE_FLUSH` with `clean_shader_core_ls` + `l2_clean` before
    `WRITE_VALUE_JOB(avail=1)` and deferred `rp4_nreset` batches). Always preserves full
    END cleans on the final fragment atom of each submit, `oq_open` (counts published by
    a later `after_frag` atom), `rp4_qw` (vertex-chain XFB/primitives/pipeline-stats
    writes — fixing a coherence hole), timestamps, `after_frag` work, `set_event`,
    pre-`wait_events` availability batches, `PANVK_FRAG_NODEP`, and resubmitted command
    buffers. Verified across 2,322,432 decision-table combinations and an adversarial L2
    eviction + TSan concurrent-poll simulator (35/35 offline tests pass, 0 stale reads,
    10/10 negative controls caught). On live BotW Kakariko Road, skips **93%** of FS/T
    END cleans (`8,866 / 9,525` atoms) and drops 60 s continuous soak peak CPU temp from
    99.5 °C to **91.5 °C (−8 °C)**.
  - **Serial-safe completed-join skip (`PANVK_RP4_JOIN_SKIP=1`):** uses syscall-free
    `kbase_kmod_atom_is_done()` to skip dependency-only join atoms when either input
    handle has already completed.

See [BotW p99 Wave 2 & Wave 3 results](../RESULTS.md#botw-p99-30-fps-locked-across-all-scenes-and-60-s-kakariko-soak-2026-12-18).

#### BotW thermal steady-state series (`p99d` → `p99e`)

Two more cumulative patches on top of `p99c` (or the combined
[distinct-ta-to-p99e patch](experiments/6g-distinct-ta-to-p99e.patch), 27 files,
+3374/−184, applying to `refs/p99a/base`) hold BotW's p90 and p95 at 33.33–33.34 ms
once the handheld is heat-soaked. Every switch defaults to 1, and `0` gives the `p99c` path.

- **[`6g-p99d.patch`](experiments/6g-p99d.patch)** (12 files, +1076/−47, applies to
  `refs/p99d/base` = `refs/p99c/tip`):
  - **P9, kbase waits flush only their own atom (`PANVK_RP4_WAIT_NOFLUSH` /
    `debug.mesa.panvk.rp4.wait_noflush`):** a timed `kbase_wait_atom()` flushes `pend_buf`
    only while its atom is still queued, checked on every 1 ms poll. On BotW: 0–2 flushes
    and 56–75 skipped per second. Offline TSan run: `JOB_SUBMIT` ioctls 3,772 → 2,141 for
    9,000 atoms.
  - **P10, VS attribute descriptor cache (`PANVK_RP4_ATTR_CACHE` /
    `debug.mesa.panvk.rp4.attr_cache`):** keeps the last 4 attribute layouts per command
    buffer, keyed by value with an FNV-1a hash and a full `memcmp`. On BotW: 91.2% hits
    (124k–132k/s).
  - P7 (role-based placement, modes 1–4) and P8 (per-word GPU gather runs) were rewritten in
    `p99e`.
- **[`6g-p99e.patch`](experiments/6g-p99e.patch)** (`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99e.zip`,
  9 files, +468/−142, applies to `refs/p99e/base` = `refs/p99d/tip`,
  zip SHA-256 `31350d3fcd9bf0f4b0c6db5bec0676a56f18cd152523b50b06abae470f296616`,
  `.so` SHA-256 `e26eded54728b04625e246c41347c8637ef255c0442b9b00823e2d94ffb82ca0`,
  `refs/p99e/tip` `5df02f1c92f975fd5fa6fc31ef758975bb48734b`,
  **promoted in the BotW profile on 2026-12-19**):
  - **P7 v2, thermal-adaptive placement (`PANVK_RP4_AFFINITY_MODE` /
    `debug.mesa.panvk.rp4.affinity_mode`, default 5):** reads
    `/proc/cpufreq/MT_CPU_DVFS_B/cpufreq_freq` at most once a second. A sample below
    1.9 GHz trips at once; recovery needs 5 straight samples at 2.3 GHz or more, and
    unreadable or invalid samples change nothing. Masks (cpu0–3 A55, cpu4–6 A78, cpu7 the
    B core), each intersected with online, non-isolated CPUs:

    | mode | crit (`GPU`, `VulkanWorker`, `GPUFencingThrea`) | guest | timing | audio |
    |---|---|---|---|---|
    | 5, B at speed | 0xf0 | 0xf0 | 0xf0 | 0x0f |
    | 5, B throttled | 0x70 | 0xff | 0xff | 0x0f |
    | 6, B at speed | 0xf0 | 0xf0 | 0xf0 | 0x0f |
    | 6, B throttled | 0xff | 0xff | 0xff | 0x0f |
    | 7 (static) | 0x70 | 0xf0 | 0xf0 | 0x0f |

    Modes 1–4 give `p99d`'s placement, mode 0 the `p99c` blanket `0xf0`, and an explicit
    `PANVK_BIGCORE` still wins. `scaling_cur_freq` read 2,600 MHz for `cpu7` through a whole
    hot hour, while this file showed it falling to 484–659 MHz, so it is the one to poll.
  - **P8 v2, per-shader template GPU gather (`PANVK_RP4_UBO_GATHER` /
    `debug.mesa.panvk.rp4.ubo_gather`):** at shader upload each VS/FS variant gets a
    64-byte aligned template whose entry k is `dst | (off >> 2) << 16`. A draw records one
    24-byte item per UBO (`fau_gpu | words << 48`, `ubo_va`, `tpl_gpu + 4 * j`), with no CPU
    word loop. At batch close one `panlib_rp4_ubo_gather_tpl` job (`KERNEL(64)`, four 16-lane
    subwarps per workgroup) runs at the head of the vertex/tiler chain, and the draws that
    read gathered words depend on it. On BotW, write-combined CPU UBO copies fell from
    523k–584k/s (70.5–81.4 MB/s with the gather off) to 0/s, 7.77–8.19 M words/s were
    gathered with 0 fallbacks, and `VulkanWorker` draw time fell to 184–202 ms/s
    (324–470 ms/s before).
  - 77 `test_p99e` tests (P8Gather 24 with 15 mutants, P7Affinity 28 with 16 mutants,
    Source 12, Patches 4, Binary 5, EarlierSuites 4) plus re-runs of `p99a` (22), `p99b`
    (21), `p99c` (35) and `p99d` (61): 216 offline tests pass.

With Eden RP4 `np168b` and zero debug props, BotW held **p90 33.33 ms and p95 33.34 ms**
over a pre-heated 120 s Kakariko Road run (29.85 fps, 98.21% within two refreshes) and a
continuous 15-minute hot soak (29.69 fps, 96.77%, AP 61.3 °C).
See [the BotW thermal steady-state results](../RESULTS.md#botw-thermal-steady-state-p90-30-fps-on-np168b-and-p99e-2026-12-19).


#### Mario Kart off a throttled cpu7 (`p99f-mk8`, not promoted)

[`6g-p99f-mk8.patch`](experiments/6g-p99f-mk8.patch) (2 files, +26/−14, applies to `refs/p99f-mk8/base` =
`refs/p99e/tip`; `refs/p99f-mk8/tip` `6a187285cccbcbadd65420d18e4a806064c694e0`) adds a ninth placement mode
and makes it the default of a Mario Kart build,
`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99f-mk8.zip` (zip SHA-256
`74411efe375e80923684c1e98e7755377ed4534ff84df4f9f10b967b10688b23`, `.so` SHA-256
`1e2a41a95b9af83fc968e7ed0cea8c86f9d1036b43f9cf358a66a588bd7557c1`, rebuilt byte for byte).
Everything else is `p99e`; modes 0–7 are unchanged, and `PANVK_RP4_AFFINITY_MODE` /
`debug.mesa.panvk.rp4.affinity_mode` now takes 0–8 (invalid values fall back to 8).

| mode | crit | guest | timing | audio |
|---|---|---|---|---|
| 8, B at speed | 0xf0 | 0xf0 | 0xf0 | 0x0f |
| 8, B throttled | 0x70 | 0x70 | 0x8f | 0x0f |

The idea was that MediaTek's PPM drops cpu7 to 659 MHz while `scaling_cur_freq` still reads 2.6 GHz,
so the scheduler keeps putting a heavy guest core there. Mode 8 uses `p99e`'s B-core poll and
hysteresis, and when cpu7 throttles it puts the three guest cores on cpu4–6 with the critical
threads, instead of mode 5's 0xff. The `p99e` P7 suite, ported with an independent mode-8 oracle,
passes 33 of 33. That includes the TSan and ASan live runs and five new mutants of mode 8's lines,
all caught.

On the device the flips worked: 84 of them in one Special Cup, each logged
`rp4 affinity: mode=8 b_khz=658750 -> throttled: crit 3 -> 0x70, guest 3 -> 0x70, timing 5 -> 0x8f`.
It still lost to `5m`. With the five heavy threads on three cores, cpu4–6 clocked lower and
Bowser's Castle fell to 53.27 fps and p90 33.32 ms. The same driver with mode 0 (`5m`'s blanket
0xf0) matched `5m`, so the rest of the `p99` stack costs Mario Kart nothing. Mario Kart stays on
`5m`. See [the Mario Kart placement results](../RESULTS.md#a-driver-that-keeps-mario-kart-off-a-throttled-cpu7-p99f-mk8).

#### Timing threads on the little cores (`p99g-mk8`, not promoted)

[`6g-p99g-mk8.patch`](experiments/6g-p99g-mk8.patch) (2 files, +41/−12, applies to `refs/p99g-mk8/base` =
`refs/p99f-mk8/tip`; `refs/p99g-mk8/tip` `b0d43b6c2fd24a48bafe5bbbcf025d4d82f08ddc`) adds a tenth placement mode
and makes it the default of a second Mario Kart build,
`Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99g-mk8.zip` (zip SHA-256
`71e3aea2bc796f6fa4d997238ede30bb01de4f536a20bcf1e4f45dbc84745d10`, `.so` SHA-256
`285f1f3421e7b9e53128717f6ed41f39f74af9bb1eab7ecc5cfc5b67b0e1b6ad`).
Modes 0–8 are unchanged, and the mode option now takes 0–9.

| mode | crit | guest | timing | audio |
|---|---|---|---|---|
| 9 | 0xf0 | 0xf0 | 0x0f | 0x0f |

Mode 9 has no thermal switch. It keeps `p99c`'s big-core placement for the heavy threads and moves the
light ones to cpu0–3. In mode 9 only, `nvservices` counts as a critical thread
(`rp4_aff_role_in_mode()`), because every guest GPU submission waits on it. An ASan/UBSan host test
of the role table found modes 0–8 identical to `p99f-mk8`'s and mode 9 as specified. On the device the
placement held (`Cpus_allowed_list`, thread samples), and it tied `5m`: 58.35 and 57.44 fps over two
Special Cups against 57.44 for the `5m` control between them. Mario Kart stays on `5m`. See
[the results](../RESULTS.md#timing-and-audio-threads-on-the-little-cores-p99g-mk8).

## Status (2026-12-05)
Works: Eden v0.2.1 boots SM3DW + Bowser's Fury on PanVK with correct rendering — including Bowser's Fury at
0.5x, which renders black on the stock Arm driver. Results are in `../RESULTS.md` (PanVK section).

## Upstream sync (2026-12-11)
The owner asked for regular checks of upstream PanVK. Two sources:
- **The kbase fork** we build on ([zenithblue-oss/panvk-kbase-android](https://github.com/zenithblue-oss/panvk-kbase-android)):
  the latest release is still v26.3.1 (2026-10-31) and `main` is still cf70e02, so our base is current. The only
  branch pushed since is D3D12 docs (`feature/dx12-12_0-implementation`, 2026-11-20). Upstream Mesa can't be used
  directly: it has no kbase (Android Mali kernel driver) backend.
- **Mesa main**: 491 panfrost commits since our base (5a07217f, 2026-09-18). Most of them are the new Rust
  compiler (`kraid`), CSF (v10+) work, and features (descriptor buffers, geometry shaders). Backported into `6l`
  because they fix Valhall / G77 code generation:
  - `03bc0ff2b` pan/compiler: Fix missing discard after atest on v9 first gen (G57/G77 hardware bug). Adapted:
    our compile inputs carry `gpu_id`, not `pan_model`.
  - `ea40598a6` pan/va: fix out-of-bounds read propagating swizzles on pseudo instructions
  - `4be8828ef`, `763ae2afa` pan/bi: deps-bitset fixes in helper-invocation analysis (out-of-bounds bit writes)
  - `aa0c65155` pan/bi: rewrite small-constant and power-of-two `fpow` into `fmul` chains
  MK8D's sparkle is unchanged on `6l` (`shots/mk8d-6l-intro5.png`). Too big to take whole: descriptor buffers and
  push-set rework (conflict with our UBO/push patches), geometry shaders.


### Check on 2026-12-14

Nothing new applies to the Mali-G77. This check was made for BotW while device testing is paused.

- **The kbase fork**: `main` is still cf70e02 and the latest release is still v26.3.1. Its newer branches and tags
  are for the G615, which uses a different job model (CSF) from the G77's.
- **Mesa main**: 15 Panfrost commits between 67e85cd29 (the 2026-12-11 check) and f8c9e3d52.
  - `8e6ad97be` pan/nir: fix unified vertex shader block walks. Our base has this code, but it runs only on v12
    and later GPUs, and the G77 is v9.
  - `c7769f63f` panvk: advertise VK_EXT_external_semaphore_drm_syncobj. It adds an extension to the advertised
    list and does not change how jobs are built or queued.
  - The other 13 are in the new Rust compiler (`kraid`), which our base does not build.


### Check on 2026-12-15

Nothing new applies to the Mali-G77.

- **The kbase fork**: `main` is still cf70e02 and the latest release is still v26.3.1.
- **Mesa main**: 6 Panfrost commits between f8c9e3d52 (the 2026-12-14 check) and 3d86b093c. All six add support
  for v15 GPUs (register counts, preload registers, kernel interface fields) or rename model macros. The G77 is v9.
