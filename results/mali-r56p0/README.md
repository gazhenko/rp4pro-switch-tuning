# Mali r56p0 rev3 on the Retroid Pocket 4 Pro

[Interactive results](https://rp4p.gazhenko.dev/#mali) · [All samples](index.json) · [Frame timer](../../harness/bench.py)

This is a test of Kirimu’s Vulkan driver inside Eden RP4 np162, on Android 13 at 1× handheld resolution. The supplied module archive has SHA-256 `8b97183aa8215cd447d5d10edb77a5bc4dd9cacb2930ea084b8a7d0653241b08`. The archive and its proprietary libraries are excluded from this repository.

## What ran

The handheld has a locked bootloader and no root access. We used the module’s 64-bit libraries with a small loader in Eden’s private driver directory. We assigned private dependency names to the bundled support libraries to avoid collisions with the system copies. We kept the module’s Android 13 Vulkan wrapper. We did not install the boot scripts, replace system libraries, set EGL properties or change the system workqueue CPU mask. The results apply to this app-local setup. System-wide Magisk performance, display behavior and boot stability remain untested.

A standalone Vulkan probe reported driver 56.0.0 and API 1.4.343. The first attempt inside Eden silently used stock 32.1.0. We discarded it. Each published sample requires a matching title ID and an in-game Eden renderer report of Mali-G77 56.0.0. Replacing a per-game driver also removes any tuning built into that driver, including stockpin and PanVK-specific optimizations. Saved emulator settings remain active. Tinykin uses a 200% speed limit.

## Reading the results

The harness measures frames Android presents to the Eden surface. It includes stalls. Screenshots bracket the timing window and video capture is off. A low 1% figure is the reciprocal of the 99th-percentile frame time. Screen refresh quantization can turn a single extra refresh into a large drop in that number. Individual JSON files contain the measured frame intervals. The paired JPEGs show the scene at the start and end.

These are short scene checks. Launches may include shader compilation or loading. Story sequences and menus have separate labels. Earlier library figures are context only, since the routes, cache state and emulator builds can differ. No driver is promoted from a single run. Check the notes for visual issues and differences in scene coverage.
