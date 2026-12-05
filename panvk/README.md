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

## Fix: `0001-android-anb-cpu-linear-fallback.patch`
- `u_gralloc_fallback_has_mapper()` exported from the fallback gralloc.
- No mapper → `GetSwapchainGrallocUsage{,2}ANDROID` add CPU-read-often usage, so Arm gralloc allocates
  linear (never AFBC with CPU usage).
- No mapper → `vk_android_get_anb_layout` accepts the ANB as `DRM_FORMAT_MOD_LINEAR`,
  `rowPitch = stride*4`, only for single-plane RGBA/RGBX/BGRA 8888 with CPU-read in its actual gralloc usage,
  stride ≥ width, dma-buf large enough. Logs `[P0A-V19-FULLPLANE] backend=anb-cpu-linear ... -> LINEAR|reason`.

## Build
Docker (linux/amd64 Ubuntu 24.04, LLVM 18 + libclc + llvm-spirv, meson ≥ 1.6, NDK r28c):
`apply-patches.sh --profile g615-v11-csf`, apply this patch, `build-android.sh --profile g615-v11-csf`.
