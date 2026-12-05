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

Runtime knobs (Android system properties, settable with `adb shell setprop`):
`debug.mesa.panvk.kbase.import.sync 0` disables the per-submit dma-buf clean (no measurable effect in BF).

## Build
Docker (linux/amd64 Ubuntu 24.04, LLVM 18 + libclc + llvm-spirv, meson ≥ 1.6, NDK r28c):
`sh scripts/prepare-rc5-tree.sh --mesa <mesa>` (release-equivalent tree; `apply-patches.sh` alone misses
jm-v7-wip and fails on `gs_bo_pool`), `git apply` this patch, then `build-android.sh --profile g615-v11-csf
--api 29`. Package `libvulkan_panfrost.so` + `meta.json` as an adrenotools zip, push to
`Android/data/dev.eden.eden_emulator/files/gpu_drivers/`, set `[GpuDriver] driver_path` to it.

## Status (2026-12-05)
Works: Eden v0.2.1 boots SM3DW + Bowser's Fury on PanVK with correct rendering — including Bowser's Fury at
0.5x, which renders black on the stock Arm driver. Results are in `../RESULTS.md` (PanVK section).
