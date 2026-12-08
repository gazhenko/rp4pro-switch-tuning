# stockpin: stock Arm driver + big-core pinning

Eden pins its emulated CPU threads (`CPUCore_0..3`) to CPU cores 0–3 (`CpuManager::RunThread`, aimed at the
Snapdragon 8 Elite). On the Dimensity 1100, cores 0–3 are the Cortex-A55 little cores. The tuned PanVK driver
re-pins Eden's hot threads to the A78 big cores from inside the process; the stock Arm driver can't.

`stockpin` is a 10 KB pass-through Vulkan HAL module for Eden's custom-driver loader (adrenotools). Its `open()`
starts a thread that pins Eden's hot threads (`CPUCore_*`, `GPU`, `VulkanWorker`, `VulkanPresent`,
`GPUFencingThrea`, `HostTiming`, `Core*`, `nvservices`, `mali-*`) to cores 4–7 every 0.5 s, then loads the real
vendor driver (`/vendor/lib64/hw/vulkan.mali.so` via `android_load_sphal_library`) and returns its hwvulkan
device unchanged. All Vulkan calls go straight to Arm's driver.

Knob: `adb shell setprop debug.stockpin.mask <hex>` (default `f0`; `0` = load the stock driver without pinning).

Since `pin-4` it also fixes the download memory type (`cachedl.cpp`): the stock driver's cached host memory is
non-coherent, so Eden's VMA put GPU→CPU download staging in uncached memory (0.7 vs 12 GB/s reads). The shim
reports the cached type as coherent and invalidates the GPU-written ranges when Eden observes the submit's
timeline value. Paper Mario 25.7 → 30.0. `debug.stockpin.cachedl=0` turns it off.

`debug.stockpin.prof=<thread prefixes>` (+ `.prof.delay`, `.prof.secs`) is an in-process sampler; output
`files/stockpin-prof.txt`, symbolize with `tools/prof/symbolize.py`. `memtypes.c` lists the driver's memory types
and their read bandwidth.

Build (NDK r28c):

    aarch64-linux-android29-clang -O2 -fPIC -fvisibility=hidden -c stockpin.c
    aarch64-linux-android29-clang++ -O2 -fPIC -fvisibility=hidden -std=c++17 -c cachedl.cpp
    aarch64-linux-android29-clang++ -shared -s -static-libstdc++ -o libvulkan_stockpin.so stockpin.o cachedl.o -ldl -llog

Package: zip `libvulkan_stockpin.so` with a `meta.json` whose `libraryName` is `libvulkan_stockpin.so`
(see `meta.json` here), copy to Eden's `gpu_drivers/`, and select it globally or per game
(`configs/per-game/<title id>.ini`).
