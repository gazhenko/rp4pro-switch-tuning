# Mali r56p0 rev3 on the Retroid Pocket 4 Pro

[Interactive results](https://rp4p.gazhenko.dev/#mali) · [All samples](index.json) · [Frame timer](../../harness/bench.py)

This is a test of Kirimu’s Vulkan driver inside Eden RP4 np162, on Android 13 at 1× handheld resolution. The supplied module archive has SHA-256 `8b97183aa8215cd447d5d10edb77a5bc4dd9cacb2930ea084b8a7d0653241b08`. The archive and its proprietary libraries are excluded from this repository.

## What ran

The handheld has a locked bootloader and no root access. We used the module’s 64-bit libraries with a small loader in Eden’s private driver directory. We assigned private dependency names to the bundled support libraries to avoid collisions with the system copies. We kept the module’s Android 13 Vulkan wrapper. We did not install the boot scripts, replace system libraries, set EGL properties or change the system workqueue CPU mask. The results apply to this app-local setup. System-wide Magisk performance, display behavior and boot stability remain untested.

A standalone Vulkan probe reported driver 56.0.0 and API 1.4.343. The first attempt inside Eden silently used stock 32.1.0. We discarded it. Each published sample requires a matching title ID and an in-game Eden renderer report of Mali-G77 56.0.0. Replacing a per-game driver also removes any tuning built into that driver, including stockpin and PanVK-specific optimizations. Saved emulator settings remain active. Tinykin uses a 200% speed limit.

## Reading the results

The harness measures frames Android presents to the Eden surface. It includes stalls. Screenshots bracket the timing window and video capture is off. A low 1% figure is the reciprocal of the 99th-percentile frame time. Screen refresh quantization can turn a single extra refresh into a large drop in that number. Individual JSON files contain the measured frame intervals. The paired JPEGs show the scene at the start and end.

These are short scene checks. Launches may include shader compilation or loading. Story sequences and menus have separate labels. Earlier library figures are context only, since the routes, cache state and emulator builds can differ. No driver is promoted from a single run. Check the notes for visual issues and differences in scene coverage.

## Library pass · December 15, 2026

We tested all 36 library entries, including both modes of Super Mario 3D World + Bowser’s Fury. We recorded 43 observations. Of the 36 games, 23 reached a gameplay sample, ten reached an intro or menu only, and three had no usable scene. The issue filter also includes Animal Crossing’s failed first launch. Two retries reached the Nook Inc. counter. The third launch measured 30.01 FPS there.

Keep the existing profiles. Super Mario 3D World reached 60.02 FPS on the opening path and Pokémon Let’s Go reached 29.98 FPS in the bedroom. Mario Kart’s two Grand Prix samples measured 41.63 and 49.47 FPS with different traffic. Breath of the Wild measured 19.17 FPS on the Great Plateau and 17.18 and 17.16 FPS in Kakariko. The Kakariko turns stopped short of the shop-facing camera angle, so those walks do not measure a like-for-like change from the library result.

The three games without a usable scene deserve attention first.

- **Metroid Prime Remastered** presented about 60 FPS while most of Frigate Orpheon was black. Compare the [Morph Ball frames](mpr.jpg) and [first-person frames](mpr-fp.jpg). The renderer logged an unsupported geometry stream. Its role in the failure is unknown.
- **Little Kitty, Big City** showed the [same bin scene](kitty.jpg) throughout the sample. The surface counter alone cannot tell us whether gameplay advanced.
- **Final Fantasy VII** stopped responding on both r56 launches. Android recorded input timeouts after frame queue waits. One control launch with the saved PanVK 5m profile (renderer report 26.2.99) and the same inputs [reached Midgar station](ff7-control.jpg). This narrows the problem to this configuration but does not isolate the wrapper from the driver.

The run used temporary configuration overrides and copies of local saves, including an unused slot for the Kakariko checkpoint. No saved driver recommendation changes as a result of this test.
