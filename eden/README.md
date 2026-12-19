# Eden RP4 build (side-by-side fork of Eden v0.2.1)

Owner decision (2026-12-08): build a modified Eden for emulator-side fixes once settings and driver levers were
exhausted. It installs as **`dev.eden.eden_emulator.rp4`** ("Eden RP4"), next to the official app; the official app
and its data are untouched.

Source: `git clone --filter=blob:none --branch v0.2.1 https://git.eden-emu.dev/eden-emu/eden.git eden-rp4`, branch
`rp4-tuning`. Changes:

1. `src/android/app/build.gradle.kts`: release builds get `applicationIdSuffix = ".rp4"` and the " RP4" name suffix.
2. BCn → ETC2/EAC transcoding (`apply_bc2etc.py`, `bc_transcode.{h,cpp}`, etcpak in `externals/etcpak`, BSD-3,
   github.com/wolfpld/etcpak @ 3d716e1). The G77 has no BC formats. Eden (stock driver) and PanVK (emulation)
   both expand BC textures to RGBA8/R8/RG8. That's 4–8x the memory of the original BC data, and LA's GPU is
   memory-starved (RESULTS.md). The fork re-encodes after Eden's decode to formats the GPU samples natively:
   BC1/2/3/7 → ETC2 RGBA8, BC4 → EAC R11, BC5 → EAC RG11. `debug.eden.bc2etc=0` turns it off.

3. Frame-pipeline tracer (`rp4_trace.{h,cpp}` in `src/common`, markers via `apply_trace.py` plus the Composite
   markers in `rp4-tuning.diff`). Off unless armed: `adb shell setprop debug.eden.trace 1` records
   `debug.eden.trace.secs` (default 10) seconds into `files/rp4-trace.bin`; `TRACE=1 harness/run_la_bench.sh` does it
   for the LA walk, and `tools/edentrace/analyze.py` reads it.
4. Applet capture blit (`renderer_vulkan.cpp`): Eden renders a copy of every frame for the system-applet capture
   buffer through a `BlitScreen` with **one** image, so `Layer::ConfigureDraw` waited for the previous frame's GPU work
   on every frame (LA: ~6.7 ms on 6 of 10 frames, on Eden's GPU thread, which the guest waits on in sync-GPU mode).
   It now rotates 3 images. `debug.eden.capture_every=N` refreshes the capture only every Nth frame (default 1).
5. ETC2/EAC added to the device's format-property table (`vulkan_device.cpp`).
6. Deferred barriers (experiments, off by default, no measured gain): `debug.eden.lazy_wfi=1` records the guest's
   wait-for-idle event after the render pass ends instead of ending it; `debug.eden.lazy_fb=1` defers the fragment
   barrier until a draw samples one of the pass's render targets. The tracer showed the passes they would save
   already end on real framebuffer switches (RESULTS.md, "Render passes on the tiler").
7. Clear on begin (`debug.eden.lazy_clear=1`, off by default, being tested): Eden begins every render pass with
   `LOAD_OP_LOAD` and clears with `vkCmdClearAttachments` inside it, so a tiler reads the old contents of every
   attachment from memory first. When a full-area, all-layer clear arrives before the pass's first draw and the
   begin command hasn't been dispatched to the worker yet, the fork patches the queued `vkCmdBeginRenderPass` to a
   render pass with `LOAD_OP_CLEAR` on that attachment (`clear_mask` in `RenderPassKey`; load ops don't affect
   render pass compatibility, so framebuffers and pipelines are reused). In LA that's 37 % of the render-target
   pixels loaded per frame; in SMB Wonder 15 %.
   Now a per-game setting, `rp4_lazy_clear` ([Renderer] in the game's ini). On for Hades (56 → ~59.5 on PanVK),
   off elsewhere: in LA it causes guest freezes (5 of 12 runs; RESULTS.md).
8. Guest-fault logger (`arm_nce.cpp`): when Eden skips a guest access fault it can't handle, it logs the PC, registers,
   code words around the PC and a frame-pointer walk (first 16 per session).
9. Narrower post-render-pass barrier (`debug.eden.rp_barrier=1`, off): no gain.
10. Lazy WFI as a per-game setting, `rp4_lazy_wfi` (`debug.eden.lazy_wfi=1` forces it everywhere): a guest
    wait-for-idle no longer ends the render pass. Its barrier is recorded when the pass ends, and a draw that
    samples one of the pass's render targets ends the pass first. On for Hades: 84 → 14 passes per frame, 58.5 → 59.8.
11. Per-render-pass GPU timestamps (`debug.eden.gpuprof=1`, read by `tools/edentrace/gpupasses.py`).
12. Query results at fences only, per-game `rp4_wfi_noquery` (`debug.eden.wfi_noquery=1` forces it):
    `WaitForIdle` skips `query_cache.NotifyWFI()`. Pending occlusion results are still synced in
    `CommitAsyncFlushes()` before a fence the guest can wait on. Each skipped sync used to end the render pass, copy
    the results with compute jobs and put a `TRANSFER → ALL_COMMANDS` barrier in front of the next pass.
    SMB Wonder 50.7 → 52.8.
13. `rp4_skip_query_sync` (`debug.eden.skip_query_sync=1`): skip the GPU-side copy of query results into guest
    buffers on PanVK, as upstream already does on the stock Arm driver and Turnip. No gain in SMB Wonder; off.
14. `rp4_query_nopost` (per-game; `debug.eden.query_nopost=1` forces it, build np1): `NotifyWFI` no longer records the
    TRANSFER → ALL_COMMANDS barrier after the query-result copies into guest buffers. On PanVK that barrier made the
    next render pass's vertex/tiler job wait for the copy, which itself waited for all fragment work, so the fragment
    slot idled on every sync point. Correct as long as no GPU command reads the query results right after (buffer
    uploads and downloads have their own pre-barriers). SMB Wonder 52.7–52.9 → 55.1–55.2; on for SMB Wonder.
15. `rp4_query_nopre` (per-game; `debug.eden.query_nopre=1`, build np2): skip the ALL_COMMANDS → TRANSFER barrier
    before the query-result copies when only the payload (guest) streamer has values pending; those values are
    CPU-generated. `debug.eden.query_nopre_all=1` skips it always (diagnostic). SMB Wonder: no gain (copies that wait
    on their own job slot don't hold anything up); off.
16. `capture_images` (`debug.eden.capture_images`, default 3, np3): how many applet-capture slots rotate; the
    per-slot wait limits how far the GPU thread runs ahead. 4 is worse in SMB Wonder; 2 = 3.
17. **`rp4_wfi_noevent`** (per-game; `debug.eden.wfi_noevent=1`, np4): `RasterizerVulkan::WaitForIdle` no longer
    records `vkCmdSetEvent` + `vkCmdWaitEvents(dst = TOP_OF_PIPE)`. With TOP_OF_PIPE as the only destination stage
    and no memory barriers, that wait orders nothing in Vulkan, but PanVK turned the pair into a GPU job that the
    next render pass waited for (~9 per frame in SMB Wonder). The render pass still ends at the WFI as before.
    **SMB Wonder 55 → 59.9 (p99 16.71 ms).**

`rp4-tuning.diff` is the diff of the release tree against the head of the `rp4-tuning` branch, which is
v0.2.1 plus three commits: the `.rp4` package suffix and `-PRP4_CPU` build option (`build.gradle.kts`), the np35
HID boot-crash guard (`npad.cpp`) and np37 `tfb_inpass` (`vk_query_cache.cpp`). New files listed above are copied
in separately and etcpak is cloned into `externals/etcpak`. To rebuild the release, start from the branch head
(not from v0.2.1, which installs over the official app's package name) and apply the diff.

Build (macOS host, JDK 21, Android SDK platform 36, build-tools 36, NDK 28.2.13676358, CMake 3.22.1, Homebrew
`pkgconf` and `glslang`): `eden/build_eden.sh` → `src/android/app/build/outputs/apk/mainline/release/`.

18. **np5 `rp4_copy_vtxonly`** (prop `debug.eden.copy_vtxonly`, off by default): narrow the pre-copy barrier of in-order buffer
    uploads to pre-rasterization stages when the destination was only read by those stages this frame (second usage tracker
    `tracker_nv` in `Buffer`, `BufferCacheRuntime::Rp4PrepareUpload`). See RESULTS.md, "In-order upload barrier".
19. **np6**: the lazy-WFI path (`Scheduler::EndRenderPass`, deferred WFI barrier) now also honours `rp4_wfi_noevent` /
    `debug.eden.wfi_noevent`. Before, lazy WFI + no-event put the PanVK event wait back.
20. **np7–np15** (documented in RESULTS.md): `debug.eden.ubo_skip` / per-game `rp4_ubo_stream` (np7/np8), upload split
    counters in `debug.eden.uplog` (np9/np10), per-game `rp4_cubo_stream` (np11), opt-in compute SSBO streaming
    `debug.eden.cssbo_stream` (np12/np13), `debug.eden.copylog` image-copy caller log (np14/np15).
21. **np16/np17: Dynarmic arm64 backend.** A direct-mapped fast-dispatch cache (65 536 entries) in front of
    `AddressSpace::GetOrEmit` for the A32 and A64 dispatchers (the arm64 backend had no FastDispatch; every indirect branch
    did a hash-map lookup). On by default; `debug.eden.nofastdisp=1` turns it off. Entries are cleared in
    `InvalidateBasicBlocks` and `ClearCache`. Also `Unsafe_IgnoreGlobalMonitor` for arm64 (as in the x64 backend): with CPU
    accuracy Unsafe, exclusive loads/stores use a per-core local monitor and a host compare-and-swap instead of the global
    monitor's spin lock. Only Dynarmic games are affected (BotW in this library; the others run on NCE).
22. **np18–np21: NCE for 36-bit programs (experiment, off).** `debug.eden.nce36=1` enables NCE for 64-bit programs with a
    36-bit address space and gives them the 39-bit layout; `debug.eden.as39=1` (+ `as39low=1`, code at 0x800'0000) does the
    same on Dynarmic. BotW fails with the 39-bit layout on both (jump to 0 in early startup; with the low code address a
    userspace panic after unmapped accesses), so it needs its 36-bit layout. np21 is installed; all of these are off by default.
23. **np22/np23: lazy DONT_CARE loads** (`debug.eden.lazy_dontcare`, per-game `rp4_lazy_dontcare` from np23, off by default).
    `RenderPassKey::dontcare_mask`; `Scheduler::Rp4FirstDrawBegin` (set by `GraphicsPipeline::ConfigureDraw`);
    `RasterizerVulkan::Rp4LazyDontCare` patches the still-unrecorded render-pass begin to a render pass whose colour target
    loads with `LOAD_OP_DONT_CARE` when the pass's first draw is a ≤ 6-vertex opaque full-surface draw into a single colour
    target with no depth (no blend, alpha test, stencil, logic op, fragment discard; full colour mask; viewport and scissor
    cover the surface). Render passes differing only in load ops are compatible, so pipelines and framebuffers are reused.
24. **np24: `rp4_hdr11`** (`debug.eden.hdr11`, per-game `rp4_hdr11`, off by default): `MaxwellToVK::SurfaceFormat` stores
    `R16G16B16A16_FLOAT` optimal images as `B10G11R11_UFLOAT_PACK32` (no alpha, no negatives, 32 bpp), which Mali-G77
    (Valhall v9) can AFBC-compress; such images are created without `MUTABLE_FORMAT` since 64-bit view formats can't alias
    them. Only for games that don't need the alpha or sign of their RGBA16F targets (and don't upload/download them via the
    CPU). See RESULTS.md (LA).
25. **np25: `rp4_drawcopy`** (`debug.eden.drawcopy`, per-game `rp4_drawcopy`, off by default): `TextureCache::CopyImage`
    does a single same-format, uncompressed, non-integer, 1-sample, 1-layer 2D colour copy as a point-filtered blit draw
    (`runtime.BlitImage`, Vulkan only) instead of `vkCmdCopyImage`, so it stays on the fragment slot. No gain on LA.
26. **np26: `debug.eden.rt_nostorage`** (off by default; keep list `debug.eden.storage_keep` = `fmt:w:h,...`):
    `Rp4DropStorage` removes `STORAGE` usage from colour-attachment images before `vkCreateImage`, so stock drivers can
    compress them. `debug.eden.storagelog=1` logs, once per image, every colour image that gets a storage view
    (`ImageView::StorageView`). No change on the PM castle (the one RT it stores to is the lit scene). See RESULTS.md.
27. **np27: compute dispatches in the pass profiler.** With `debug.eden.gpuprof=1`, `RasterizerVulkan::DispatchCompute`
    also wraps each direct dispatch in timestamps and traces it (`GpuDispatch` = pipeline id, `GpuDispatchDim` = group
    counts); `tools/edentrace/gpupasses.py` lists them as `csXxYxZ` entries next to the render passes.
28. **np28: guest memory clears free pages instead of writing zeros.** `HostMemory::ClearBackingRegion` uses
    `madvise(MADV_REMOVE)` on the memfd backing for zero fills of 64 KiB or more, and only memsets the unaligned edges.
    Before this, Metroid Prime Remastered's boot touched ~3 GB of guest heap with `memset`, and all of it stayed resident.
29. **np29: `debug.eden.memlog=<MiB>`** logs every Vulkan image, buffer or memory commit of at least that size, with running
    totals (logcat `rp4 memlog`). Debug only.
30. **np30: transform feedback buffers are capped.** `UpdateTransformFeedbackBuffer` clamps sizes of 64 MiB or more to
    the mapped contiguous range and then to 64 MiB, the same way vertex buffers are clamped. Metroid Prime Remastered binds
    transform feedback with a ~4 GiB size when the opening cutscene starts. The buffer cache created a 4 GiB VkBuffer, the
    driver committed it, and the low-memory killer then killed system_server, which looks like a phone restart.
31. **np31: early framebuffer release** (`debug.eden.hwc_early=1`, off by default; read once per process).
    `HardwareComposer` held each acquired guest framebuffer for `swap_interval` vsyncs before releasing it. A
    double-buffered 30 fps game (BotW) blocks in `DequeueBuffer` until that release and queues its next frame ~2 ms
    later, just after a vsync. The frame then waits ~15 ms for the next vsync to be acquired and another 33 ms of
    hold: every frame takes exactly 3 vsyncs (50 ms), whatever the CPU/GPU cost (trace
    `results/trace/botw-np7-ubo64k-tr`). With the switch on, a non-overlay buffer is released right after its
    composite is recorded. The swap-interval pacing still counts from the acquire frame, and vsyncs without a new
    buffer don't re-composite, so the guest can't overwrite a buffer that is still to be shown.
32. **np32: more detail in the frame trace.** `Queue` and `Dequeue` carry the buffer slot. `HwcAcquire` carries
    `result | frames_since_last_acquire << 4 | should_try_acquire << 12`. `analyze.py` masks the result with `& 15`.
33. **np33: `debug.eden.swap_cap=N`** (off by default, experiment): clamps guest swap intervals 2–4 to at most N in
    `NormalizeSwapInterval`. BotW asks for interval 3 (20 fps) on every frame in the Shrine of Resurrection. The np32
    trace shows the composer skipping at `since = 2` and acquiring at `since = 3`.
34. **np34: `debug.eden.stocklike=<mask>`** (diagnostic, default 0): makes the shader profile look like the stock
    Mali driver's, which lacks these features: 1 = no dual-source fragment output, 2 = no demote-to-helper (OpKill),
    4 = no clip distances, 8 = no denorm / NaN-preserve float controls, 16 = no multi-viewport / VS layer output.
    Used to test whether MK8D's PanVK-only sparkle came from Eden using features the stock driver doesn't have
    (it didn't: mask 31 changes nothing).
35. **np35: HID boot-crash guard.** An Android motion-sensor event that arrives while a game is still booting reached
    `NPad::ControllerUpdate` before the HID service had created its applet resource (SIGSEGV at 0x188, seen once on
    an MK8D boot). It now returns early when the applet resource or the controller device isn't set up yet.
    LA smoke test on np35: 56.45 fps (unchanged).
36. **np36: `-PRP4_CPU=cortex-a78`** builds the native code with `-mcpu=cortex-a78 -O3` instead of generic ARMv8
    `-O2`. BotW was unchanged (20.19 vs 20.22), so np35 stays installed (RESULTS.md, 2026-12-11).
37. **np37: `debug.eden.tfb_inpass=1`** (default off). When the guest writes a streaming byte count report while a
    render pass is active, transform feedback ends straight into the query bank slot (End is allowed inside a render
    pass), and the next Begin resumes from there. Before, the render pass was ended to copy the counter. Metroid
    Prime Remastered writes one after every morph ball effect draw. Within noise in Metroid's morph ball, because a
    guest fragment barrier still ends the pass at each effect draw (RESULTS.md, 2026-12-11).
38. **np38–np43: BotW update diagnostics** (all default off, 2026-12-11).
    - `debug.eden.romfs_dump=1` copies the files listed in `files/rp4-romfs-dump.txt` out of the final patched RomFS.
    - `debug.eden.dmastat=1` logs DMA engine path counts every 2 s and checksums the first 3000 texture uploads.
    - `debug.eden.viewlog=1` logs each image → view format reinterpretation.
    - `debug.eden.broken_views=1`, or per-game `rp4_strict_views`, makes the texture cache create a new image instead
      of a format-reinterpreting view.

    None of these fixes BotW 1.6+/1.9.0 corruption on this device (RESULTS.md, 2026-12-11).
39. **np44 (2026-12-11): duplicate colour render targets, deferred clears, present wait.** Found by two Fable 5.2
    research agents (notes in `results/neon-botw-notes.md`, `results/neon-la-notes.md`; patches
    `results/neon-botw-rt-alias.patch`, `results/neon-la-defer-clear-present-wait.patch`).
    - **Masked duplicate render target left unbound** (`src/video_core/rp4_rt_alias.h`, on by default,
      `debug.eden.rtalias=0` turns it off). When two colour slots hold the same surface and one has colour mask 0,
      that slot isn't attached (texture cache) and its format is NONE in the pipeline key. A tiler writes back every
      attachment's tile buffer, so the masked copy's stale tiles overwrote the real ones: the BotW 1.6/1.9 noise,
      and the dark v1.0.0 shrine.
    - **Deferred clears** (per-game `rp4_defer_clear`, needs `rp4_lazy_clear`; `debug.eden.defer_clear=1`). A full
      clear of a framebuffer that isn't the open pass is remembered and becomes the next pass's `LOAD_OP_CLEAR`,
      or a `vkCmdClear*Image` if the image is used another way first. LA: 9 clear-only passes per frame gone.
    - **Present wait** (per-game `rp4_present_wait`; `debug.eden.present_wait=1`). Waits for the frame's blit fence
      on the present thread before `vkQueuePresentKHR`, outside `submit_mutex`. PanVK on kbase can't export a fence
      for unfinished work, so `vkQueuePresentKHR` blocked until the frame was done while holding the submit mutex,
      and the next frame couldn't be submitted: frames never overlapped on the GPU.
    - `debug.eden.wfi_flush=N` / `rp4_wfi_flush` (experiment, no gain). `debug.eden.lazy_flush` (worse) was only in the BotW agent's side build `nb4`.
40. **np45 (2026-12-11 night): typed integer fragment outputs on PanVK** (`vk_pipeline_cache.cpp`, on by default on
    PanVK; `debug.eden.int_outputs=0` = upstream behaviour, `=1` = on for any driver). Upstream Eden declares integer
    fragment outputs only on MoltenVK; elsewhere every output is a float. For a UINT/SINT attachment that value is
    undefined in Vulkan. The stock Mali driver keeps the raw bits; PanVK converts numerically, saturating to
    0 / 0xFFFFFFFF. That broke MK8D's reflection cube, which it encodes to BC3 through RGBA32UI targets: the
    overbright white kart shine. Diagnostics added (default off): `debug.eden.dumpcube=<n>` (dump cube and
    RGBA32UI images, `tools/cubedump.py` reads them) and `debug.eden.bclog=1` (RGBA32UI render targets and BC3 copies).
41. **np46: `debug.eden.flush_draws=N`** (default unset = 512 on Android). `RasterizerVulkan::FlushWork` submits every
    N draws instead of 512 (rounded up to a multiple of 4). On BotW 1.9.0, 1024 matched the default (24.07 / 24.18) and
    1536–2048 were slower (22.8–23.6): fewer pass splits, but the GPU waits longer for each batch. Diagnostic only.
42. **np47: `rp4_nce_gpuwrites`** (per-game; `debug.eden.nce_gpuwrites=1` forces it; default off). The core of upstream
    Eden #4604: when an NCE guest access faults on a page the GPU still has newer writes for (`GPU::MustFlushRegion`),
    `Memory::InvalidateNCE` leaves the mapping alone, and `ArmNce` emulates the one instruction
    (`HandleGuestAlignmentFault`'s interpreter) instead of invalidating and retrying. It targets Paper Mario's NCE fault
    loop. Upstream's partial-page buffer-cache changes are not ported.
43. **np48–51, Mario Kart CPU scheduling experiments.** The [worker and CPU tests](experiments/np48-50.patch)
    and [separate CPU placement test](experiments/np51.patch) are optional patches against np47.
    The installed build omits these changes. See the [Grand Prix runs](../RESULTS.md#mario-kart-stadium-cpu-scheduling-in-grand-prix-2026-12-12).
44. **np52–53, Android 30 fps pacing.** On Android API level 30 and newer the swapchain
    skips the frame pacing option during image acquisition. With `Renderer.frame_pacing_mode=1`
    (Target_30), np53 waits until the next 30 fps deadline immediately before presentation and
    outside the queue submission mutex. A delay over half a frame resets the schedule.
    Automatic pacing and the other targets keep the original path. This is an opt-in
    for 30 fps games. It does not increase the rendering rate. The np52 debug switches
    were removed. Run `python3 -I eden/test_present_deadline.py` to test the deadline
    function in the patch with a C++20 compiler.
45. **np54–55, guest mutex contention.** The [diagnostic patch](experiments/np54.patch)
    is for np53 only. During a race it reads `debug.eden.guest_spins` every 128
    guest mutex requests on each host thread. Trace events 29–33 record arbitration,
    entering the wait queue, releases, direct handoffs and release hints seen during
    the delay. Analyze a six-second trace with
    `python3 -I tools/edentrace/arbitration.py /path/to/rp4-trace.bin`.
    The np55 build removes this instrumentation. Its per-game `[Cpu]` setting
    `rp4_guest_spins` defaults to zero and caps the delay at 16,384 loop iterations.
    A release hint can shorten that delay. Eden still performs its usual locked
    check before queueing. The change applies only to Android on ARM64.
46. **np55, per-game fragment barriers.** `[Renderer] rp4_lazy_fb=true` selects the
    existing `debug.eden.lazy_fb` experiment for a single title. It leaves an active
    render pass open until a later draw reads a render target or another operation
    ends the pass. The default is off. For a trace without the matching unstripped
    library, `python3 -I tools/edentrace/renderpasses.py <trace-directory>` reports
    sizes and repeated framebuffer IDs without guessing caller names.
47. **np56 and np57, game thread priority.** The [np56 trial](experiments/np56.patch)
    is relative to np55 at `cc33073`. For np57 the only new control is
    `[Cpu] rp4_guest_priority=true`. The default is false. With multicore
    emulation on Android ARM64, the first three guest cores request nice −4
    if their existing priority is lower. A rejected request leaves the threads
    at their existing priority. The core used by the emulated system and the
    rendering threads keep their normal policy. Check the actual values with
    `adb shell 'ps -T -p $(pidof dev.eden.eden_emulator.rp4) -o COMM,NI,PSR'`.
    See the [Grand Prix runs](../RESULTS.md#mario-kart-game-thread-priority-2026-12-12).
48. **np58 to np60, uploads and presentation.** The [np58](experiments/np58.patch)
    and [np59](experiments/np59.patch) experiments both use np57 at
    `3548269` as their base. The np60 build adds two Android renderer options
    that default to off. `rp4_upload_pages=8` lets the Vulkan buffer cache
    extend a one-page CPU upload over at most eight adjacent eligible
    pages. The limit defaults to zero and is capped at eight. The
    [test](test_uploads.py) covers boundaries, missing mappings and GPU writes.
    `rp4_fence_only=true` requires `rp4_present_wait=true`. The present
    thread waits on the copy fence and skips a redundant binary semaphore
    after the wait succeeds. The BotW profile combines both with the existing
    `rp4_cubo_stream=true` for compute uniforms. See the
    [forest walks](../RESULTS.md#botw-forest-uploads-and-presentation-2026-12-12).
49. **np61 and np62, display timing experiment and NCE fix.** The
    [np61 patch](experiments/np61.patch) applies to np60 at `f38c9ea`.
    The np62 build leaves that experiment out and corrects a separate
    problem in `ArmNce::UnlockThread`. An interrupt before the guest
    starts can leave the thread parameters empty or stale. The unlock
    must preserve the scheduler's TLS registers. The
    [test](test_nce_tls.py) needs `EDEN_SRC` pointing to the patched
    checkout. See the [device check](../RESULTS.md#botw-display-timing-and-nce-thread-state-2026-12-12).
50. **np63, display timing test.** The [test patch](experiments/np63.patch)
    applies to np62. The 24 ms request improved average timing error but
    produced more long frames. See the [two delays](../RESULTS.md#botw-timing-against-fixed-display-slots-2026-12-12).
    The saved build remains np62.
51. **np64, longer guest wait.** Apply [np63](experiments/np63.patch)
    and [np64](experiments/np64.patch) to np62 to reconstruct the
    [32,768 iteration test](../RESULTS.md#mario-kart-at-32768-iterations-2026-12-12).
    The saved build retains the 16,384 limit.
52. **np65 and np66, native execution stores.** When the NCE interpreter
    handles writes to a tracked page, np65 can now store interleaved
    vectors with ST4 and np66 also implements single-lane ST1. Both
    handlers cover forms without writeback and use tracked guest memory.
    The [comparison test](test_nce_stores.py) checks them against Arm
    hardware on Arm64 and a scalar reference elsewhere. Run
    `python3 -I eden/test_nce_stores.py` at the repository root.
    See the [Paper Mario results](../RESULTS.md#paper-mario-courtyard-and-native-stores-2026-12-12).
53. **np67 and np68, CPU waits and the presentation queue.** Both
    [np67](experiments/np67.patch) and [np68](experiments/np68.patch)
    apply to the np66 emulator source in tuning commit `97b1c93`.
    The np68 test APK contains both. With a nonzero guest spin limit,
    `debug.eden.mutex_probe=1` checks for a changed tag and reports
    batches of waits. Mode 2 checks without logging. See the
    [race measurements](../RESULTS.md#mario-kart-when-the-lock-has-already-changed-2026-12-12).
    For Android 30 fps pacing after a completed copy fence,
    `debug.eden.reserve_us` can take the submission lock up to
    3,500 µs early. Both tests default off. Set the relevant property
    before launch and clear it afterward. Use
    `python3 -I tools/edentrace/submission_waits.py rp4-trace.bin`
    on a local capture. The reader accounts for queue waits that
    begin before the usual presentation marker. The
    [prior trace](../results/trace/botw-np60-forest-pair-a/overlap.json)
    showed an average overlap of 1.87 ms with graphics submissions.
54. **np69, release after the queue test.** Rebuilding np66 without
    the two experimental patches produced the same native library.
    The [release comparison](../RESULTS.md#botw-on-the-restored-release-2026-12-12)
    pools four forest walks. The [queue test](../RESULTS.md#botw-and-the-graphics-queue-before-each-deadline-2026-12-12)
    documents why the lock still stays free until the pacing wait ends.
55. **np70 and np71, panel timing.** The [np70 experiment](experiments/np70.patch)
    accepts the phase of a measured refresh over USB. The [np71 experiment](experiments/np71.patch)
    initializes from Vulkan timing feedback. Apply either patch individually
    on np69. Run `python3 -I eden/experiments/test_refresh_feedback.py`
    for simulated clock, pause and unavailable timestamp cases. See
    [the measured refresh](../RESULTS.md#botw-and-the-physical-display-refresh-2026-12-12)
    and [the three timing offsets](../RESULTS.md#botw-with-timing-from-vulkan-2026-12-12).
56. **np72, restored release.** The [installed build](../RESULTS.md#release-after-the-timing-tests-2026-12-12)
    uses the np66 source with no timing experiment. Its native library
    matches the one in np66 and np69 byte for byte.
57. **np73, game thread idle waits and worker placement.** Apply the
    [diagnostic patch](experiments/np73.patch) on np72. In the
    [Grand Prix trials](../RESULTS.md#mario-kart-worker-placement-and-idle-waits-2026-12-12)
    an idle wait helped more than moving the Vulkan worker. The test
    controls are Android properties and default to zero.
58. **np74, per-game idle wait.** Eden reads
    `[Cpu] rp4_idle_us` only for the first three cores when multicore
    emulation is enabled on Android ARM64. Zero disables polling. The
    budget is capped at 50 microseconds. The interrupt check under the
    original lock is unchanged. See the [longer Grand Prix tests](../RESULTS.md#mario-kart-per-game-idle-wait-over-90-seconds-2026-12-12)
    for the reason the 32 µs trial stayed off. Run
    `EDEN_SRC=/path/to/eden python3 -I eden/test_idle.py` against the
    patched tree for checks of early, mid-poll and parked interrupts.
59. **np75 and np76, Kakariko image copies.** The first probe identified
    pairs of textures. The [np76 diagnostic patch](experiments/np76.patch)
    applies to np74. Use it with the [trace reader](../tools/edentrace/cube_trace.py)
    to [count copies and matching faces](../RESULTS.md#kakariko-cube-faces-2026-12-12)
    on complete guest intervals. The reader rejects a saturated capture.
60. **np77, six color attachments in Breath of the Wild.** At 1× on Vulkan,
    `[Renderer] rp4_cube_rt=true` lets six padded 16×8 render targets write
    directly to the six 8×8 faces of an existing 16×16 B10G11R11 float
    cube texture. Each GPU address must identify the expected layer at
    mip level 1, in order, with a matching format and a zero-origin 8×8
    clip. All six slots are checked again together if a target or the clip
    changes. Other layouts use the existing path. The option defaults
    to false and the profile enables it only for BotW. The release removes
    the diagnostic property and counters. Run
    `EDEN_SRC=/path/to/eden python3 -I eden/test_cube_rt.py` to check the
    matching rules, including partial and mixed-layer bindings.
61. **np78, Vulkan buffer usage.** Before moving an upload to the early
    command buffer, check exactly the 64-byte blocks covering a nonempty
    range. Use the last included byte for the final mask. Invalid ranges
    block reordering and an empty range has no effect. Record external
    and indirect accesses, and mark persistent vertex bindings even when
    the bind command itself is still valid. Run
    `EDEN_SRC=/path/to/eden python3 -I eden/test_usage.py` with a C++20
    compiler and the undefined behavior sanitizer. See the
    [Kakariko upload diagnostics](../RESULTS.md#kakariko-upload-diagnostics).
62. **np79, unbound graphics slots.** Leave absent or masked output
    slots as float when selecting shader output types. Decode the real
    target formats as before, including the signed and unsigned integer
    outputs for PanVK. In the Android vertex-buffer loop skip a slot
    only if its binding is null, its size is zero and it is clean. A
    dirty null slot still participates in rebinding. A clean live slot
    still synchronizes and updates the usage mask. Run
    `EDEN_SRC=/path/to/eden python3 -I eden/test_empty_slots.py` to
    compile the affected loops with a recording backend and check
    the decisions. See [the two device tests](../RESULTS.md#empty-graphics-slots-in-kakariko-and-mario-kart-2026-12-12).
63. **np80 and np81, frame submissions in Kakariko.** Apply the
    [np80 experiment](experiments/np80.patch) to np79 for timing data.
    Set `debug.eden.blit_tick` to 1 before launch to use the frame’s
    submission number or 0 for the control. Compare an Eden trace with
    simultaneous SurfaceFlinger timestamps using
    `python3 -I tools/edentrace/copy_timing.py TRACE LATENCY`. This probe
    assumes the BotW profile with both presentation waits enabled.
    The np81 release removes the probe and property. When
    `rp4_present_wait` and `rp4_fence_only` are enabled, the copy waits
    for both image acquisition and the frame’s render semaphore. After
    the host checks the copy fence, Eden can safely use the frame’s
    own render submission for the next wait on that image. A zero or
    later number leaves the original value in place. No other profile
    enables this path. Run
    `EDEN_SRC=/path/to/eden python3 -I eden/test_present_tick.py` to
    check the release logic against a mock fence. See the
    [Kakariko measurements](../RESULTS.md#kakariko-frame-waits-2026-12-12).
64. **np82, np83 and np84, Kakariko on the main road.** Apply the
    [np82 patch](experiments/np82.patch) or the [np83 patch](experiments/np83.patch)
    separately to np81. The patches use different trace events.
    With np82, set `debug.eden.gpuprof=1` before launch to collect GPU
    timestamps during a trace. Leave it off for performance measurements.
    Set `debug.eden.boundary=128` to allow a submission between passes
    after 128 draws or dispatches, or 0 to disable it. The normal
    `debug.eden.flush_draws` limit is 512. Run
    `python3 -I tools/edentrace/batches.py TRACE THRESHOLD` with the
    chosen boundary. With np83, use `debug.eden.combine=16` to group
    commands while the Vulkan worker has work queued, or 0 for the
    control. Run `python3 -I tools/edentrace/worker_chunks.py TRACE`.
    For either build without GPU timestamps, run
    `python3 -I tools/edentrace/scene_sizes.py TRACE` to count recurring
    render areas. TRACE is the path to the binary event file. Clear
    the properties after testing. The [device comparisons](../RESULTS.md#kakariko-gpu-timing-and-submission-boundaries-2026-12-12)
    showed no reliable performance improvement. The installed np84
    restores np81 with an identical native library.
65. **Kakariko depth passes and image downloads.** Apply each patch to
    np81 or np84 separately. Set the properties before launch and clear
    them after testing. TRACE is the binary Eden trace file.
    * [np85](experiments/np85.patch) records depth passes and changes the
      draw limit with `debug.eden.depth_cap=1280`. Set it to 0 for the
      control. Run `python3 -I tools/edentrace/depth_passes.py TRACE CAP`
      with the value you used.
    * [np86](experiments/np86.patch) tracks image downloads and reports
      whether a download reads an active attachment. Run
      `python3 -I tools/edentrace/downloads.py TRACE`.
    * [np87](experiments/np87.patch) and [np88](experiments/np88.patch)
      group downloads with `debug.eden.read_group=1`. Set it to 0 for
      individual transfers. Run
      `python3 -I tools/edentrace/readback_groups.py TRACE`. On the
      host, `python3 -I eden/experiments/test_staging_copies.py` checks
      the np88 command sequence against simulated copies.
    * The [village harness](../harness/bench_botw_kakariko.sh) accepts
      `BOTW_ROAD_TURN_SECONDS=0.37` to turn a little less on the road
      and reduce interruptions by the gate guard. The default is 0.47.
      Match the turn for each pair and check all four gameplay shots.
      Run `bash harness/test_botw_kakariko_route.sh` to check the input
      sequence and safety checks offline.
    * The [two comparisons](../RESULTS.md#kakariko-depth-passes-and-image-downloads-2026-12-12)
      showed no consistent improvement. Eden RP4 np89 restores the
      np81 native library and leaves the game profiles unchanged.
66. **Kakariko graphics uniforms.** Apply the
    [np90](experiments/np90.patch) and [np91](experiments/np91.patch)
    patches separately to np89. Use the
    [road route](../harness/bench_botw_kakariko.sh) with
    `BOTW_ROAD_TURN_SECONDS=0.37`. Before launch, set
    `debug.eden.ubo_reuse=0` for normal allocations or 1 for the
    128-entry table of small uploads. In np91, 2 enables the 32-entry
    table of larger uploads, 3 enables both tables, and 5 or 7 adds
    direct comparison within a guest page to modes 1 or 3 respectively.
    Clear the property after testing. Run
    `python3 -I tools/edentrace/uniform_reuse.py TRACE` with the Eden
    event file. Marker 150 identifies the mode. Markers 130 through 149
    report requests, bytes, hits, bytes saved and comparisons with
    unequal contents for each size class. Run
    `python3 -I eden/experiments/test_uniform_reuse.py` for the
    [host checks and device comparisons](../RESULTS.md#kakariko-graphics-uniforms-2026-12-12).
    Eden RP4 np92 restores the np81 native library. The uniform
    experiment is absent from the installed build.
67. **Kakariko draw calls and register writes.** Apply either experiment
    separately to the np81 source. [np93](experiments/np93.patch)
    records direct draw arguments and generic shader output counts.
    [The draw report](../tools/atrace/draw_work.py) takes simultaneous
    PanVK and Eden recordings. Keep the Eden capture short enough to
    stay below 1,048,576 events. [np94](experiments/np94.patch) adds
    `debug.eden.cmd_batch`. Bit 0 groups pending register writes in
    increasing DMA packets and bit 1 combines Maxwell flags as each
    list is drained. Set the property before launching the app. Zero
    disables both. The [device comparison](../RESULTS.md#kakariko-command-processing-2026-12-12)
    used 3 and 0. Run `python3 -I eden/experiments/test_command_batch.py`
    for the host checks. Eden RP4 np95 restores the np81 native library.
68. **December 13 nightly comparison.** The [Eden rebase](experiments/np96.md)
    uses master e6bedeeef. Apply np96 and then np98
    to the pinned source. The second patch restores the saved filtering
    choices. The [profile notes](experiments/np96.md#matching-the-timing-values-games-see)
    cover the change to GPU timing. [Grand Prix](../RESULTS.md#grand-prix-with-matching-gpu-timing-2026-12-13)
    improved with the two nightly builds. [Kakariko](../RESULTS.md#kakariko-with-matching-gpu-timing-2026-12-13)
    slowed on both drivers. The rollback build np99 uses the same code as
    np95 and the same native library as np81. Only the Android version
    code changed from np95 to allow an in-place restore.
69. **np112, Mario Kart guest and graphics scheduling.** On Android
    ARM64, `[Cpu] rp4_guest_priority=true` now requests nice −16 on
    the first three multicore game threads, with a fallback to −4 if
    the stronger request fails. It preserves a higher existing priority.
    The system core and renderer retain their original priorities.
    With this option enabled, the NvMap free request gives the emulator
    GPU thread time to finish commands already submitted. It checks the
    queue before taking NvMap locks and stops waiting on shutdown or at
    an 8 ms deadline. It does not wait for physical GPU completion.
    Only the [Mario Kart profile](../configs/per-game-rp4/0100152000022000.ini)
    enables the priority option. Separately, this profile sets
    `rp4_idle_us=8` for short waits on those three game threads.
    See the [startup trace](../RESULTS.md#tracking-the-mario-kart-startup-read-2026-12-13)
    and [race results](../RESULTS.md#grand-prix-on-eden-rp4-np112-2026-12-13).
    To check both branches, set `EDEN_SRC` to the patched source, then run
    `python3 -I eden/test_guest_priority.py` and
    `python3 -I eden/test_nvmap_wait.py` in the tuning repository.
70. **np130, Dynarmic instruction decoding and block linking.** The
    [release patch](rp4-tuning.diff) computes the ARM, Thumb, VFP and
    Advanced SIMD instruction masks at compile time. It also uses a
    segmented map for incoming block references on the ARM64 backend.
    The new decoder calculation applies to 32-bit guests, including
    Mario Kart 1.0.0. BotW 1.9.0 uses NCE. No profiles changed. The
    native library is identical to np122. The APK version code increased
    to install over the diagnostic builds. See the
    [matched races](../RESULTS.md#grand-prix-on-eden-rp4-np130-2026-12-13)
    and [Kakariko verification](../RESULTS.md#kakariko-on-eden-rp4-np130-2026-12-13).
    With `EDEN_SRC` set to the patched checkout, run
    `python3 -I eden/experiments/test_a32_masks.py` and
    `python3 -I eden/experiments/test_segmented_refs.py`.
    If Eden has multiple cached copies of unordered_dense, set
    `UNORDERED_DENSE_INCLUDE` to the include directory used by Eden.

71. **np138, ordered access to the exclusive monitor.** On Android
    ARM64, each caller takes an unsigned ticket. The owner advances
    the serving counter with release ordering. A waiter monitors
    the counter and can wait for an event, then verifies its turn
    with an acquire load. This keeps one global lock and preserves
    reservation invalidation across all cores. A preempted owner
    or next waiter can delay other callers. The change also applies
    to the monitor used by emulated system calls under NCE.
    [Grand Prix results](../RESULTS.md#grand-prix-on-eden-rp4-np138-2026-12-13)
    and [Kakariko check](../RESULTS.md#kakariko-on-eden-rp4-np138-2026-12-13)
    include the thermal and pacing tradeoffs. With `EDEN_SRC` set
    to the release checkout on an ARM64 host, run
    `python3 -I eden/experiments/test_np136.py`.

72. **np162, read-backs in CPU-cached memory** (released 2026-12-14).
    The per-game setting `rp4_dl_cached` (Renderer, off by default;
    `debug.eden.dl_cached=1` forces it on) puts download staging
    buffers in memory the CPU caches. On PanVK that memory is not
    coherent, so Eden invalidates a buffer before each CPU read,
    after the GPU finished the copy, and once when the buffer is
    created. Without such memory Eden keeps the coherent kind. Copy
    [`rp4_invalidate_download.h`](rp4_invalidate_download.h) to
    `src/video_core/`. On for BotW with the Distinct driver:
    [Kakariko and forest walks](../RESULTS.md#np162-cached-read-backs-as-a-release-candidate-2026-12-14).
    With `EDEN_SRC` set to the release checkout, run
    `python3 -I eden/experiments/test_np162.py`.

### Shared memory lock experiments

[Direct ARM64 locking](experiments/np132.patch) is an experiment against
np130. The [race and isolated timings](../RESULTS.md#mario-kart-with-direct-arm64-locking-2026-12-13)
explain why I rejected direct locking. The np133 recovery
build carries the same native library as np130.

For an isolated comparison, point `BASE_SRC` at the np130 checkout and
`DIRECT_SRC` at a copy with np132 applied. Set `EDEN_SRC` to the patched
copy, `OAKNUT_INCLUDE` to its Oaknut include directory and `NDK_CXX` to
the NDK's `aarch64-linux-android30-clang++` executable. Run
`python3 -I eden/experiments/compile_lock.py` in a working directory
outside the source tree using the absolute path to the script. Run the
resulting `lock_bench` on the awake Retroid. It requires access to cores
4–6 and stops if thread placement fails. On an ARM64 host run
`python3 -I eden/experiments/test_np132.py` with `EDEN_SRC` set as above.
Set `BOOST_INCLUDE` if Boost is installed outside Eden's dependency cache.

For [np134](experiments/np134.patch), apply the patch to the np130
source with `src/common/rp4_trace.cpp` already present. Keep the driver
profiler off. This Android ARM64 diagnostic only registers the three
game cores when the per-game priority setting is active. It checks
that SIGPROF is unused before installing its process-local handler.
Arm the existing Eden trace for 93 seconds alongside GTL and a
90-second benchmark. The trace is limited to frame events and samples
from late guest frames. Run
`python3 -I tools/edentrace/stall_samples.py BENCH.json rp4-trace.bin usage.bin`
to obtain [aggregate results](../RESULTS.md#sampling-mario-kart-stalls-on-np134-2026-12-13).
The instruction categories and offsets are specific to the np134 build.

[Queued locking on np136](experiments/np136.patch) applies to np130
independently of np132 and np134. It changes the shared Dynarmic lock
on Android ARM64. The [first race](../RESULTS.md#mario-kart-with-queued-locking-on-np136-2026-12-13)
used external counters. To test the lock on an ARM64 host, set
`EDEN_SRC` to the patched checkout and run
`python3 -I eden/experiments/test_np136.py`. This exercises the same
C++ monitor using four workers, including a queue across counter wrap.
The [first unprofiled drive](../RESULTS.md#queued-locking-without-profiling-on-np136-2026-12-13)
missed six refreshes, but the second launch hit the temperature
cutoff. The np137 recovery build has the same native library as np130.

[The event wait patch](experiments/np138.patch) includes the queue
from np136. Apply just this patch to np130 if reconstructing that
change alone. The cumulative release patch already includes it. The same
[monitor test](experiments/test_np136.py) works on either queued lock.
The Android implementation checks ownership after every wake, including
spurious events. See the [Grand Prix samples](../RESULTS.md#grand-prix-with-queued-event-waits-on-np138-2026-12-13)
for timing, temperature and graphics checks.

### Direct buffer uploads

[The np141 patch](experiments/np141.patch) applies to the np138 release
source. It keeps the Vulkan buffer cache's buffers mapped and adds
`rp4_direct_upload` (or `debug.eden.direct_upload=1`), off by default.
With it on, a synchronized upload is written into the buffer from the
CPU when no command this frame touches those bytes and the GPU has
finished every earlier submission that did. Each buffer keeps the
64-byte blocks touched in its last three used frames with the
scheduler tick of each. `debug.eden.direct_log=1` logs the routing
every two seconds under the `eden-rp4` tag, in total and per binding
site. The [Kakariko and LEGO runs](../RESULTS.md#writing-buffer-uploads-from-the-cpu-2026-12-13)
showed no gain and a changed picture in LEGO. The G77 PanVK builds
read uniforms on the CPU from mapped buffers, so a mapped cache buffer
can be read before a queued copy fills it. Do not ship this option
without settling that.

### Fragment waits on buffer uploads

[The np148 patch](experiments/np148.patch) applies to the np138 release
source. It adds `rp4_frag_scope` (or `debug.eden.frag_scope=1`), off by
default. With it on, a buffer upload asks the driver to wait for
earlier fragment work only when a fragment job may have used the
destination in the last three frames, or when an older such use has not
finished on the GPU. The wait after a render pass is recorded when
something first needs it, and the upload command buffer's closing
barrier is skipped when nothing used that buffer.
`debug.eden.fslog=1` logs the routing every two seconds under the
`eden-rp4` tag. The stage masks rely on how PanVK maps stages to job
slots, so do not use the option with another driver.

To test the usage record, set `EDEN_SRC` to the patched checkout and
run `python3 -I eden/experiments/test_np148.py`. The
[trace replay](../RESULTS.md#kakariko-fragment-waits-on-buffer-uploads-2026-12-14)
gives the most it can save. It has not run on the device.

[The np149 patch](experiments/np149.patch) also applies to the np138
release source and includes np148. It adds the test property
`debug.eden.frag_scope_ex`, a bit mask that only applies with
`rp4_frag_scope` on. Bit 1 lets an image download skip the wait when
no render pass since the last recorded wait wrote its source image.
Bit 2 does the same for a compute dispatch that writes no image,
samples no such image and writes no buffer range a fragment job may
use. The scheduler keeps the list of those images in
`rp4_pending_images.h`. Test it with
`python3 -I eden/experiments/test_np149.py`. `debug.eden.fslog=1`
adds a second log line with the counts for downloads and dispatches.
It has not run on the device either.

[The np150 patch](experiments/np150.patch) is np149 plus logging:
with `debug.eden.fslog=1` it prints every two seconds how many image
downloads there were by pixel format, image size, mip level, copy
extent and number of destination buffers. Nothing else changes.

np154 replaced np148 to np153 and is part of the np157 patch below: a
[review](../RESULTS.md#review-of-np149-and-the-np151-fixes-2026-12-14)
found cases where the changes up to np151 could let a job run too
early. np152 keeps the same settings and fixes them. Downloads skip the wait only
into a staging buffer, the list of pending images is emptied only by
a dispatch that waits itself and is not empty, any other work that
may draw into an image makes every image pending, as does a fragment
shader that writes a storage image, and the barrier after the early
uploads is always recorded. Test it with
`EDEN_SRC=/path/to/eden python3 -I eden/experiments/test_np152.py`
as well as the two earlier tests. np153 adds two diagnostics to
np152: the download log prints the image type, and
`debug.eden.nodl=1` leaves out the downloads queued when a marked
render target is bound, to measure what they cost. The np148 to
np157 builds also contain the np146 change, which does nothing
unless `rp4_all_cores` is set. np154 adds `debug.eden.dlonce=1`: an
image queued for download several times since the last commit is
copied once, which leaves guest memory the same
(`test_np154.py`).

[The np157 patch](experiments/np157.patch) replaces np154 and adds
`debug.eden.dl_fragdst=1`, for the
[trial driver that keeps a barrier's scope](../panvk/README.md#keep-a-barriers-scope-after-slot-2-work).
The next render pass's vertex job then does not wait for an image
download. With the property on:

| Where | Change |
|---|---|
| After an image download into a staging buffer | The barrier's second scope is the fragment, compute and transfer stages, the mask the driver keeps. No GPU job reads a staging buffer, and only those stages can write the image next. |
| Before that copy | A barrier from the compute stage to every stage. Slot 2 work recorded earlier is ordered ahead of later vertex jobs by this barrier. A download recorded right after another narrowed one leaves it out. |
| The barrier that ends the early uploads of the next submission | The same mask instead of every stage, when the download was the last command of its submission and the new submission has no early uploads. Otherwise that barrier would make the vertex job wait again. A submission with no commands, which follows every fence, hands this on to the next one. |
| The first draw with a vertex, tessellation or geometry shader that writes images | One barrier to every stage, and every later barrier is the full one. Such a shader runs in the vertex job and could write the image during the copy. |

With `debug.eden.fslog=1` the log counts the narrow barriers and how
many submissions used the mask in their first barrier. The property
relies on PanVK: the barrier also moves the image back to the general
layout, which does nothing on that driver, and the Vulkan rules would
have a later vertex shader that samples the image wait for it. Do not
set it on another driver. np155 and np156 were earlier forms that
reviews found had no effect on downloads; do not run them. On the
device ([np157 runs](../RESULTS.md#np157-on-the-device)) its Eden
ordering changes gave no gain; the trial driver has not run.

[The np158 patch](experiments/np158.patch) applies on top of np157 and
adds the per-game option `rp4_late_dl` (`debug.eden.late_dl=1`). When
every download queued at a guest fence is a pitch-linear image of at
most 1 MiB that was downloaded in each of the last 30 frames, the
fence stays a stub and nothing is submitted for it. The copies are
recorded as usual and the pixels reach guest memory once the host GPU
has finished them and every older fence-bound commit has been
written. A guest write, a direct download, an unmap or a delete
cancels a pending write. Queued downloads of a deleted or unmapped
image are dropped, also with the option off. Check it with
`EDEN_SRC=/path/to/eden python3 -I eden/experiments/test_np158.py`.
On Kakariko's road it wrote three quarters of the downloads late with
the picture intact and gained nothing
([runs](../RESULTS.md#np158-write-the-read-backs-a-frame-late)).

[The np159 patch](experiments/np159.patch) applies on top of np158 and
adds a uniform ring in CPU-cached, non-coherent memory, off unless
`debug.eden.ubo_cached=1`. Streamed uniform buffers are copied into a
64 MiB ring instead of the write-combined stream buffer, and the Vulkan
worker cleans the written ranges from the CPU cache before each
submission. When the cached memory type is missing or the ring cannot
be allocated, Eden logs it and keeps the stream buffer. Every two
seconds the log line `cached uniform ring/2s` counts the bytes,
requests, fallbacks, cleaned bytes and cleaning time. Pair it with the
[wbfast driver](../panvk/README.md#read-cached-uniforms-without-invalidating-them).
Check it with `EDEN_SRC=/path/to/eden python3 -I eden/experiments/test_np159.py`.
On Kakariko's road the ring served every request and cut the driver
thread's time, but the walk did not run faster
([runs](../RESULTS.md#np159-and-distinct-on-the-device)).

[The np160 patch](experiments/np160.patch) applies on top of np159 and
adds two spans to Eden's frame-pipeline trace (`debug.eden.trace=1`).
`FenceForced` (29) covers a guest fence wait that makes Eden release
its own fences, and `PopFlushes` (30) covers the fence thread's writes
of finished read-backs into guest memory: argument 0 is the part that
holds the texture and buffer cache locks, argument 1 the query part.
It also adds `debug.eden.acquire_nowait=1`, which lets a guest fence
wait pass without signalling an extra host fence at the Low GPU
accuracy. On Kakariko's road no fence wait forced a release, and the
fence thread held both cache locks for 68–70 ms of every second
([runs](../RESULTS.md#np160-trace-spans-for-fences-and-the-fence-thread)).

[The np161 patch](experiments/np161.patch) applies on top of np160 and
adds `debug.eden.dl_cached=1`. Download staging buffers then come from
memory the CPU caches but that is not coherent, instead of the
uncached memory that Vulkan's allocator picks on PanVK. Every reader of
downloaded data invalidates the buffer after the GPU has finished and
before its first read, and a new cached buffer is cleaned once when it
is created. The log line `download staging memory` reports the memory
in use, and `cached download invalidates/2s` counts buffers, bytes and
time. Check it with
`EDEN_SRC=/path/to/eden python3 -I eden/experiments/test_np161.py`.
On the release driver it cut the fence thread's lock time by four
fifths
([runs](../RESULTS.md#np161-read-backs-in-memory-the-cpu-can-cache)).

[The np162 patch](experiments/np162.patch) applies to the np138
release on its own and became the release on 2026-12-14 (item 72 above). It
carries np161's change as the per-game setting `rp4_dl_cached`
(Renderer, off by default; `debug.eden.dl_cached=1` still forces it
on). The memory type is named `CachedNonCoherent`: dedicated, mapped,
CPU-cached and not coherent. The setting is read when the renderer is
created at game boot. Check it with
`EDEN_SRC=/path/to/eden python3 -I eden/experiments/test_np162.py`.
A review of the port found nothing blocking and noted three things
that were already true of the release: Android keeps one game's
per-game settings for the next game launched in the same process,
download copies end with barriers that do not name host reads (PanVK
makes the data visible anyway), and calling VMA's invalidate from the
fence thread relies on the vendored VMA 3.3.0 taking no lock.

73. **np164, lockless PanVK present and closed-loop VSync PLL**
    ([incremental patch](experiments/np164.patch), 2026-12-17):
    - **Lockless `Swapchain::Present`** (`vk_swapchain.{h,cpp}`, default on;
      `debug.eden.present_nolock=0` restores the lock): skips `scheduler.submit_mutex` on
      Android when the driver is `VK_DRIVER_ID_MESA_PANVK` and
      `render_semaphore == VK_NULL_HANDLE` (fence-only), eliminating 9–15 ms present
      stalls behind `VulkanWorker::Submit` (`QueuePresent` p99 `9.56 → 0.53 ms`, max
      `15.08 → 1.10 ms`).
    - **Closed-loop VSync PLL** (`rp4_present_pll.h` → `src/video_core/renderer_vulkan/`,
      per-game `Renderer.rp4_vsync_pll`, default off; `debug.eden.vsync_pll=0|1` forces):
      enables `VK_GOOGLE_display_timing` on Android 30+ and phase-locks `Target_30`
      presents to the panel's measured refresh period `T` (1/16 EMA, 16.661 ms on RP4 Pro).
    - **Cached uniform ring** (`Renderer.rp4_ubo_cached`, default off; `np159` port):
      kept off for BotW after re-testing confirmed a +4.1 ms/f `GPU`-thread regression
      from Cortex-A78 WB write-allocate L2/L3 cache pollution.

74. **np165, GPU-thread CPU optimizations**
    ([incremental patch](experiments/np165.patch), 2026-12-17):
    - **E4 (`rp4_dirty_flags.h` → `src/video_core/engines/`):** replaces `std::vector<bool>`
      dirty flags with four 64-bit words, packs both dirty tables into `u16`, inlines
      `ProcessDirtyRegisters` / `DmaPusher::CallMethod`, and batches consecutive
      non-executable incrementing DMA methods.
    - **E5 (`macro_interpreter_fast.h` → `src/video_core/`):** pre-decodes Maxwell macros
      once and executes on local stack state with a flat 4096-entry `MacroEngine` cache
      and `std::visit` dispatch (`debug.eden.macro_stats=1` diagnostic).
    - **E6:** fast scalar pre-checks in `GraphicsPipelineCacheKey::operator==` and
      `FastTag`/`last_transition` in `vk_graphics_pipeline.cpp` `Next()`.
    - **E7:** splits `Scheduler`'s single condition variable into `worker_cv` and `drain_cv`
      (~80% fewer wakeups, TSan-verified).
    - **E8a / E8b (`rp4_uniform_reuse.h` → `src/video_core/buffer_cache/`):** default-on
      intra-draw UBO stream dedup (`debug.eden.ubo_intradraw=1`) and opt-in cross-draw
      `Renderer.rp4_ubo_reuse` (default off — regressed BotW by −1.5 fps due to snapshot
      `memcmp` on the GPU thread; stays off).

75. **np166, `VK_GOOGLE_display_timing` `desiredPresentTime` and backward rebase**
    ([incremental patch](experiments/np166.patch), 2026-12-18):
    - Sets `VkPresentTimeGOOGLE::desiredPresentTime = V_k - T/4` (`4.17 ms` clear of
      Android 13 SurfaceFlinger's upper `V_k` hold boundary and `12.50 ms` past `V_{k-1}`,
      cutoff at `V_{k-1}`, guarded by a runtime `CLOCK_MONOTONIC` check;
      `debug.eden.pll_dpt=1` default).
    - Raises `DEFAULT_TARGET_US` from `26'500` to `29'500` (`clamp 18–32 ms`) and switches
      stall recovery to a backward rebase (`s.next = ready - off; s.pending_paced = s.locked && !rebase;`)
      that eliminates 4-refresh (`66.65 ms`) recovery stalls (28/28 offline tests, 235,548
      unit checks under ASan/UBSan).

76. **np167, burst-immune VSync PLL slip threshold** (released 2026-12-18,
    [incremental patch](experiments/np167.patch),
    [cumulative np162 → np167 patch](experiments/np162-to-np167.patch),
    APK SHA-256 `37512dee44412e5aa9359855a0d9642431d14a86a817f8fe3061ef929b0077e7`):
    - Raises the VSync PLL slip detector from `2 of 8` at `10.5 ms` (`np166`) to
      **`4 of 8` at `11.5 ms`** (`SLIP_LATE_FRAMES = 4`, `SLIP_MARGIN_US = 18'000`),
      preventing isolated 1–2 frame gameplay spikes from triggering self-inflicted
      3-refresh slips after the spike has already recovered (0/0 slips across all 7 burst
      models in offline simulation vs 3,078–5,942 in `np166`; 32/32 `test_np167` +
      33/33 `test_np164` + 8/8 `test_np165` + 8/8 `test_np162` pass under ASan/UBSan/TSan).
    - Copy `rp4_present_pll.h` → `src/video_core/renderer_vulkan/`,
      `rp4_dirty_flags.h` → `src/video_core/engines/`,
      `macro_interpreter_fast.h` → `src/video_core/`, and
      `rp4_uniform_reuse.h` → `src/video_core/buffer_cache/` alongside the refreshed
      `rp4-tuning.diff`.
    - Promoted on the RP4 Pro with `PanVK 6g-afbc-h16-distinct-ta-p99c` and
      `rp4_vsync_pll=true` for BotW (`30.01 fps`, `p99 = 33.34 ms` over a continuous 60 s
      Kakariko Road soak, **0 slips**, `99.67%` on 2v; Impa's Gate `30.01 / 29.98 fps`,
      `p99 33.35 ms`; Great Plateau Forest `30.01 / 30.01 fps`, `p99 33.34 ms`) and
      cross-game verified on Link's Awakening (`59.79 fps`, `p99 16.69 ms`, `99.61%` on 1v).
      See [BotW Wave 2 & Wave 3 results](../RESULTS.md#botw-p99-30-fps-locked-across-all-scenes-and-60-s-kakariko-soak-2026-12-18).

77. **np168b, GPU-thread CPU work (E11–E16) and direct intra-library calls**
    (released 2026-12-19, [incremental np167 → np168b patch](experiments/np168b.patch),
    [cumulative np162 → np168b patch](experiments/np162-to-np168b.patch), 25 and 50 files,
    source tree `f214f70aba7404d25f0ac71e4ac97fb6bdcf8d28`,
    APK SHA-256 `865f1de5936200cec8df3547d6af7541cac5908859b1608c1e78be80ebefbbe6`):
    - New header `rp4_np168.h` → `src/video_core/` reads each switch once into a static.
      Every switch is a `debug.eden.*` property that defaults on; `0` restores `np167`:

      | Property | Default | Change |
      |---|---|---|
      | `worker_draws` | 32 | E11: hand recorded work to `VulkanWorker` every 32 draws instead of 4 (`4` or `0` = np167); the 512-draw flush points are unchanged |
      | `fast_tickwork` | 1 | E12: lockless atomic early-out in `TickWork` |
      | `rt_alias_gate` | 1 | E12: reuse the `AliasedRenderTargetDropMask` computed in `PrepareDraw` |
      | `usage_reset_range` | 1 | E12: `ResetUsageTracking` clears only the touched range |
      | `fast_settings` | 1 | E12: cached `debug.eden.ubo_skip` and hot Settings reads |
      | `ubo_faststream` | 1 | E13: streamed uniform buffers skip `FindBuffer`, `CreateBuffer` and `TouchBuffer` |
      | `fast_desc` | 1 | E14: TIC/TSC and texture-handle reads through cached host pointers, invalidated by page-table and device-map epochs |
      | `fast_cbuf_flush` | 1 | E15: `FlushCaching` passes a span instead of a heap copy and batches query and shader invalidation |
      | `fast_vtx` | 1 | E16: vertex and index buffers skip `SynchronizeBuffer` while a per-range CPU-write counter is unchanged, and mark usage once per frame |

    - `rp4_dirty_flags.h` (copied again here) marks the `Rp4DirtyFlags` accessors
      `always_inline`. It changes code generation only and has no switch.
    - **E13 crash fix.** In `np168`, a binding that skipped `FindBuffer` kept `BufferId{}`
      (`0xFFFFFFFF`), not `NULL_BUFFER_ID`, and the bind indexed `slot_buffers` with it: BotW
      crashed on its first draw. `np168b` streams such a binding and returns before any
      `slot_buffers`, `TouchBuffer` or `Offset` use. A regression test compiles the real
      `common/slot_vector.h` and reproduces the old crash under ASan.
    - **`-Wl,-Bsymbolic-functions`** on `libyuzu-android.so` (`jni/CMakeLists.txt`):
      `R_AARCH64_JUMP_SLOT` relocations fall from 24,922 to 376 (−98.5%, all imports), and the
      library shrinks by 1.18 MB. Exports, `JNI_OnLoad` and the `Java_*` entry points are unchanged.
    - Offline: `test_np168` (36), `test_np167_on_np168` (32), `test_np164` (33), `test_np165` (8)
      and `test_np162` (8), 117 in all, pass under ASan/UBSan/TSan.
    - `rp4-tuning.diff` is refreshed to the `np168b` tree; copy `rp4_np168.h` and
      `rp4_dirty_flags.h` alongside it.
    - Promoted with PanVK `6g-afbc-h16-distinct-ta-p99e` for BotW, zero debug props: pre-heated
      120 s Kakariko Road **29.85 fps, p90 33.33 ms, p95 33.34 ms** (98.21% within two refreshes);
      15-minute hot soak **29.69 fps, p90 33.33 ms, p95 33.34 ms** (96.77%, AP 61.3 °C). Link's
      Awakening on its untouched profile measured 59.89 fps (p99 16.69 ms).
      See [the BotW thermal steady-state results](../RESULTS.md#botw-thermal-steady-state-p90-30-fps-on-np168b-and-p99e-2026-12-19).
