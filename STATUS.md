# Status: every Switch title on the device at 60 fps, 720p

Goal (owner, 2026-12-06): every Switch game on the RP4 Pro (Eden v0.2.1, handheld 1.0x = 720p) at a 60 fps
average. Updated and pushed after each title or driver milestone. Details and raw data are in `RESULTS.md` and
`results/`.

Driver: tuned PanVK by default; games where the stock Arm driver is faster use it through `tools/stockpin` via per-game configs (`configs/per-game/`). Each row names the driver its numbers came from; the current build is `rp4-g77-5m`
(`panvk/0003-rp4-g77-perf-cumulative.patch`). Metric: `bench.py` (SurfaceFlinger presented frames), 30 s windows
of gameplay after loading.

**Right now (2026-12-10, ~18:45):** **Metroid's morph ball went from ~31 to ~53 fps** (first person stays 60) with a new per-game PanVK driver, `6i`. The ball's effect runs a geometry shader with transform feedback about 340 times a second, and the driver captured it on a single GPU workgroup; `6i` spreads the capture across the GPU. The first version crashed the GPU on one effect until its walk was rewritten without stack memory. The artifacts you recorded (28 bad frames in your 13:07 clip) did not show up on `6i`: 0 bad frames on the landing pad and 0 in 60 s on your Tallon Overworld save, which is restored and unchanged. **Settings not saving was this harness's fault**: files it pushed were read-only to Eden. It's fixed on the device and in the scripts. With the new keys, **Mario Kart 8 Deluxe and LEGO Horizon now boot** (title screen / first menu), not benchmarked yet. LA on `6g-afbc-sc10-h16`: 57.25, 5-min soak 55.19, 0 flashes. Still open: Metroid ball ~53 of 60, LA short of 60, Paper Mario castle ~20–25 of 30, BotW 20 of 30. Global driver `5m`, 720p everywhere.

| Title | Title ID | Keys | Status | fps @ 720p | Notes |
|---|---|---|---|---|---|
| Super Mario 3D World | 010028600EBDA000 | ok | ✅ | 1-1 **59.96** (p99 16.70 ms), World 1 map **59.92** on `4o` | |
| Bowser's Fury | 010028600EBDA000 | ok | ✅ | **59.96 / 59.89** on `5h` (p99 16.70 ms), 59.77 / 59.76 on `5d`, 58.89 / 59.06 / 59.03 on `4z` (was 57.3–57.8 on `4o`–`4x`) | Uses the handheld 60 fps patch, `patches/bf-handheld-60fps.pchtxt`. GPU-bound now (90 % busy). |
| Mario Kart 8 Deluxe | 0100152000022000 | ok | ❔ boots (Eden RP4) | Title screen at 59.9 after the keys update (2026-12-10 evening); no gameplay bench yet | Was blocked on `master_key_11`; keys updated by the owner. |
| ANIMAL WELL | 010020D01AD24000 | ok (`_10`) | ✅ | **59.96** (p99 16.69 ms, GPU 47 %) | First room, running and jumping. |
| Celeste | 01002B30028F6000 | ok | ✅ | **59.99** (p99 16.68 ms, GPU 17 %) | Forsaken City gameplay. Runs v1.0.0.0, because Eden doesn't apply the update in `updates/`. |
| FINAL FANTASY IV | 01004B301415A000 | ok | ✅ | opening scene **59.83** (p99 16.68 ms) | The GPU hang in the airship-to-Baron transition is fixed in `4o` (7 of 7 runs OK). |
| FINAL FANTASY VI | 0100AA001415E000 | ok | ✅ | opening **59.96**, Magitek march **59.92** (GPU 31 %), Narshe battle **59.96**; 60.0 after a 12-min soak | Found the fd leak below (presentation froze after ~9 min on `4o`). |
| Little Kitty, Big City | 01000A4019FA2000 | ok (`_10`) | ✅ 30 (30 cap) | gameplay **29.93** at 100 %; at speed limit 200 %: PanVK 31.1 (GPU 85 %), stock + `stockpin` 35.2 (GPU 76 %, CPU 87 °C) | 2-vsync cap like Tinykin, but GPU-bound at 720p: 60 needs ~1.7× the GPU. Per-game config: stock + `stockpin`, speed 100 % (200 % gives uneven 30/60 pacing and its game speed is unverified). | Meets the owner's 30 fps target for 30 fps games (2026-12-09).
| Pokémon Brilliant Diamond | 0100000011D90000 | ok | ✅ **59.7** (Eden RP4) | Twinleaf outdoors, walking (`run_pbd_outdoor.sh`): **Eden RP4 np4 + per-game `rp4_wfi_noevent`: 59.32 / 59.59, 5-min soak 59.68, p99 16.7 ms** (without: 57.0 / 57.8); Lucas's bedroom → outside, walking: **Eden RP4 + per-game `rp4_lazy_clear`: 57.17 / 57.56 / 57.98** vs 52.71 / 53.28 / 52.91 / 54.04 without (same build, alternating; GPU 88 %); per-game ini runs 56.94 / 59.31 (route ended indoors); Lucas's bedroom, walking: PanVK `5h` **51.78**, `5g` 50.83, `5d` 49.03; `4x` **46.6 / 49.4** (GPU 77 %) with per-game speed limit 200 %; stock + `stockpin` 40.1; intro 30.0 at 100 % | Same 2-vsync cap as Tinykin, lifted the same way (the fade into the Rowan scene takes 2.1 s at both 100 % and 200 %; play time counts real minutes). Now GPU-bound on PanVK. Per-game config `configs/per-game/0100000011D90000.ini`; bench `harness/run_pbd_bench.sh` (needs a bedroom save). |
| Sea of Stars | 01008C0016544000 | ok | ✅ | first area **59.8** (p99 16.71 ms, GPU 59 %); `4t`: 6-min opening run, no crash | Crashed in the driver ~4 min into the opening until `4r` (push-descriptor overflow, see below). |
| Stardew Valley | 0100E65002BB8000 | ok | ✅ | farm **59.99** (p99 16.68 ms, GPU 25 %), farmhouse 60.02 | New save, walking on the farm with the D-pad. In character creation, two single frames had missing text labels (not yet checked against the stock driver). |
| Super Mario Bros. Wonder | 010015100B514000 | ok (`_10` with update) | ✅ 59.9 | **Eden RP4 app (np4)** + per-game `rp4_wfi_noquery` + `rp4_query_nopost` + `rp4_wfi_noevent`: **59.92 / 59.89**, 5-min soak **59.92** (p99 16.70 ms, no faults). Before: nopost 55.4, noquery 53.0, official app 50.7. Flower Kingdom opening: PanVK `5m`, per-game speed limit 200 % + `fast_gpu_time=1` **50.0 / 50.15 / 50.02**; without `fast_gpu_time` 47.73 / 47.85 (GPU 77 %); at 0.5x (diagnostic only) **59.8**; PanVK `5i` with per-game speed limit 200 % **47.76 / 47.82** (400 %: 49.2, unlimited: 48.8; 100 %: 42.5 / 43.1); `5h` 48.34 / 48.23 (global limit was 200 %), `5g` 46.47 / 46.92, `5d` 43.86 / 43.95 (GPU 75 %), `5a` 43.0–43.2; stock + `stockpin` 40.7 / 42.2; plain stock 37.5 / 43.7 | Frames alternate 16.7/33.3 ms; no stage saturated (GPU 68 %, `VulkanWorker` 35 %); the frame chain is latency-bound. UBO push off: 38.4. Uses the global PanVK driver since `5d` (stockpin override dropped). Per-game config `configs/per-game/010015100B514000.ini` (speed limit 200 %). |
| The Alto Collection | 01006B100E44C000 | ok | ✅ | Alto's Adventure **59.96** (p99 16.7 ms, GPU 18 %), Alto's Odyssey **59.89** (p99 16.7 ms, GPU 19 %) on `4t` | First run of each game, jumping every 1.5 s. |
| The Legend of Zelda: Link's Awakening | 01006BB00C6F0000 | ok | ⚠️ ~57.3 / soak 55.2 (Eden RP4 np30 + PanVK `6g-afbc-sc10-h16`) | Mabe Village walk: **np30 + per-game `6g-afbc-sc10-h16` (16 tiler heaps): 57.25 on the device (836 MHz, GPU 91 %), recorded 53.25 with 0 flashes, 5-min soak 55.19**; **np26 + per-game PanVK `6e-afbc-sc10` + `rp4_wfi_noquery`: 56.94, recorded 55.01 with 0 flashes, 5-min soak 54.59 (2026-12-10)**; `6e-afbc` alone 55.51 / 55.33; earlier **Eden RP4 np13 + per-game PanVK `6e` + `rp4_wfi_noevent` + `rp4_lazy_clear` + `rp4_cubo_stream`, async GPU off: 52.36 / 52.87 / 52.66, 5-min soak 51.51**, 0 freezes in ~40 RP4 launches since np8; official app stock + `stockpin` + async off 50.21 (0.5x diagnostic: 57.4) | **Flashing fixed (2026-12-08):** the dark frames came from Eden's async GPU emulation (the auto-exposure value was consumed out of step), on both drivers. Per-game config: stock + `stockpin`, async GPU emulation off. Interiors ~59. PanVK `5m` + async off: 39.6 / 39.6, 0 flashes. |
| Tinykin | 0100A73016576000 | ok (`_0d`) | ✅ | gameplay, walking: **59.80** (p99 16.70 ms, GPU 54 %) on stock + `stockpin` with per-game speed limit 200 %; PanVK `4x` 57.6 at 200 %; 29.99 at the default 100 % | The game caps itself at 30 by waiting for 2 vsyncs. Eden's speed limit scales only the emulated vsync rate, and the game times its logic by the real clock, so at 200 % it renders 60 at normal game speed (checked: dialog text and walk timing match 100 %). Per-game config `configs/per-game/0100A73016576000.ini`. Needed its update v0.4.0 (the base NSP has no ExeFS). |
| Untitled Goose Game | 010082400BCC6000 | ok | ✅ | garden, walking: **59.83 / 59.96** (p99 16.71 ms, GPU 74 %) on stock driver + `stockpin`; plain stock 58.75, PanVK `4t` 55.1 | Per-game driver: `configs/per-game/010082400BCC6000.ini`. |
| FINAL FANTASY I | 01000EA014150000 | ok | ✅ | world map walking **59.96** (p99 16.69 ms, GPU 24 %) on `5m` | Names via `kbname.sh` / Y (Suggested Names). |
| FINAL FANTASY II | 01006B7014156000 | ok | ✅ | opening battle **59.11** (p99 16.7 ms), Altair throne room **59.96** on `5m` | |
| FINAL FANTASY III | 01002E2014158000 | ok | ✅ | first battle **59.05**, Altar Cave walking **59.96** (p99 16.7 ms) on `5m` | |
| FINAL FANTASY V | 0100AA201415C000 | ok | ✅ | opening scene **59.96** (p99 16.70 ms, GPU 38 %) | New (laptop). |
| FINAL FANTASY VII | 0100A5B00BDC6000 | ok | ✅ native rate | Midgar opening: field 30 (median frame 33.4 ms), battle ~15, GPU 20 % | New (laptop). The game's own rates (as on PS1/Switch). |
| FINAL FANTASY VIII Remastered | 01008B900DC0A000 | ok | ✅ native 30 | field **30.79** (p50 33.36 ms, GPU 14.5 %) | 30 fps game (field). |
| Cat Quest | 0100A2F006FBE000 | ok | ✅ | opening scene **59.96** (GPU 12 %) | New (laptop). Its update is an `.nsz`. |
| BLANC | 010039501405E000 | ok | ✅ | opening cutscene **51.6** on `5m` (GPU 77 %), 48.4 with caches off; `5k` 27.3 (GPU 93 %); gameplay (wolf cub in the snow) 26.1 on `5k` | New. 30 fps game on Switch (drops below 30 in handheld per reviews). Fixed by native subgroup shuffle (`5m`). |
| Hades | 0100535012974000 | ok | ✅ **59.8** (Eden RP4) | first room, running and attacking: **Eden RP4 + per-game `rp4_lazy_wfi` + `rp4_lazy_clear`: 59.77 / 59.83, 5-min soak 59.72, p99 16.7 ms** (every frame on vsync, GPU 51 %); clear-on-begin alone 58.9–59.6; **Eden RP4 + per-game clear-on-begin 59.63 / 59.14 / 58.85 / 58.96 / 59.21, 5-min soak 59.66** (p99 16.72 ms); Eden RP4 without it 56.0–58.2; first room, running and attacking: 57.15 / 56.3 / 56.8 on `5m`; standing 59.65–60.0; at 0.5x resolution (diagnostic only) **59.77**; stock + `stockpin` 36.0; speed limit 200 %: 51.4 | **GPU-bound, not CPU-bound** (corrected 2026-12-08): `CPUCore_0` is 98 % guest code, 42 % of it on one instruction, a spin-wait on the GPU. Combat frames rasterize ~21.5 M quads (≈90 screens of alpha layers) at ~790 MHz. | New. 60 fps game on Switch. |
| Hollow Knight: Silksong | 010013C00E930000 | ok | ✅ **59.5** (Eden RP4, global `5m`) | Moss Grotto opening, walking/jumping (v655360 update, game 1.0.30000): **59.54 / 59.57**, p99 16.7 ms, GPU 35 % | New 2026-12-10 (owner's Downloads; streamed to the SD card). New game in profile slot 1. |
| Kirby and the Forgotten Land | 01004D300C5AE000 | ok | ✅ 30 (30 cap, Eden RP4) | first island, running: **Eden RP4 np4 + per-game `rp4_wfi_noevent`: 30.00 / 29.94, per-game ini 29.98 / 29.96** (without 29.70 / 29.62); earlier first island, running: 29.46 / 29.41 (GPU 84–87 %) from the start point; 27.1 / 25.8 further in (median 33.4 ms, p99 67–83 ms) (further-in spot not re-measured with noevent) | New. 30 fps game on Switch. GPU-bound on vertex work: ~920 K triangles/frame, vertex shaders spill ~2,900 values (fragment 0). Spill reserve 0 vs 4: no change. |
| Super Mario Odyssey | 0100000000010000 | ok | ✅ 59.9 (opening) | Cap Kingdom arrival, walking: **59.91** (p99 16.72 ms, GPU 56 %) on `5m`, second run (first run 56.2 while compiling shaders) | New (owner, 2026-12-09). Update v1.4.1. Heavier kingdoms not measured yet. |
| Metroid Prime Remastered | 010012101468C000 | ok | ⚠️ 60 walking / ~53 morph ball (Eden RP4 np30 + PanVK `6i`) | Frigate landing pad (`run_mpr_ball.sh`): **`6i` first person 60.02 (GPU 48 %), morph ball 52.53 (p50 16.66 ms)**; was 59.97 / 31.27 on `6h7`; mixed play recording 56.76, owner's Tallon save 56.1; walking bench on np30 + `5m` 59.22 / 59.56; 16.5-min soak with free memory steady at ~2.05 GB | **Play it in the RP4 app.** Out-of-memory restarts fixed in np30. Morph ball: transform feedback capture parallelised in `6i` (RESULTS.md); the remaining cost is two extra GPU barrier jobs per effect draw. 0 artifact frames in two `6i` recordings. |
| The Legend of Zelda: Breath of the Wild | 01007EF00011E000 | ok | ⚠️ 20 of 30 (Eden RP4) | Shrine of Resurrection, walking: **Eden RP4 np8 + per-game `rp4_ubo_stream` (PanVK `5m`): 20.08 / 19.99 (6a)**, p50 50 ms; official app `5m` 17.05, `6a` 16.3, stock pin-2 12.7; 0.5x (diagnostic) 18.7 | New (owner, 2026-12-09), 30 fps game. Update v1.6.0 + DLC 1. Per-game `configs/per-game-rp4/01007EF00011E000.ini`. Guest-CPU-bound on the Dynarmic JIT: BotW is 64-bit but uses a 36-bit address space, which Eden's native mode (NCE) doesn't support. Per 50 ms frame: busiest guest core ~34 ms, GPU thread ~35 ms, GPU ~39 ms. Eden RP4 np17 adds a JIT fast-dispatch cache and a lock-free exclusive monitor (guest-core CPU −8 %, fps unchanged); NCE with a 39-bit layout makes BotW crash at startup (RESULTS.md). |
| Paper Mario: The Origami King | 0100A3900C3E2000 | ok | ⚠️ 30 cap, dips to 22 | castle courtyard: **Eden RP4 + per-game `rp4_wfi_noevent` 23.3 / 21.7** (off 21.4 / 20.9); castle courtyard (`run_pm_castle.sh`): **18.9–20.4** on Eden RP4 (GPU-bound: one G-buffer pass takes ~23 ms of ~46 ms per frame; RESULTS.md); opening **29.95 / 30.0** (p99 50–67 ms) on stock + `pin-4` (cached download memory); festival town 27.6–29.1; castle cutscene 22–24 (GPU-bound); stock `pin-2` 25.3–26.2; PanVK 12 and mostly black | Per-game config: stock `pin-4` + **Dynarmic** (NCE hangs after the opening dialogue). Not a stall: the first load is long and taps were too short. Crashed PanVK's compiler until `5i`. |
| Pokémon: Let's Go, Pikachu! | 010003F003A34000 | ok | ✅ native 30 | bedroom **29.98** (p50 33.36 ms, GPU 19 %) on `5m` | 30 fps game. Set player 1 to **single right Joy-Con** in Eden (the game rejects the Pro Controller). |
| Octopath Traveler | 010057D006492000 | ok | ✅ native 30 | traveler select 29.98 (GPU 32 %); 29.96 at a 200 % speed limit | 30 fps game on Switch (UE4 cap, real-time limiter). |
| Animal Crossing: New Horizons | 01006F8002326000 | ok | ✅ 30 (game cap) | island (Dodo Airlines dock, walking): **29.96** on `5m` (p50 33.36 ms, GPU 76 %); intro (Nook Inc. counter): **29.98** on `5k` (GPU 53 %); 18.2–18.4 on `5i` (GPU 89 %) | New (Nextcloud). 30 fps game on Switch. Crashes on the stock driver. Fixed by the `5k` spill-reserve change (RESULTS.md). Island gameplay not reached yet. |
| LEGO Horizon Adventures | 010073C01AF34000 | ok | ❔ boots (Eden RP4) | Reaches the data-consent screen at ~57 after the keys update (2026-12-10 evening); no gameplay bench yet | Was blocked on `master_key_11`; keys updated by the owner. |

Keys column: `harness/nsp_keygen.py` reads the NCA headers of each NSP (and its update) over adb and checks the highest
`master_key_XX` they need against prod.keys. It prints no key material. Every title's own content decrypts with the
installed keys.
Updates: Eden's game folder had deep scan off, so nothing in `updates/` was ever applied (Celeste, FF IV/VI, etc. ran their base versions). Deep scan is now on, and `harness/title.sh` opens Eden's game list before launching so the updates get registered. Titles measured before 2026-12-07 evening ran without their updates.
Not counted: `Cat Quest` (only a macOS `._` metadata file is on the card, no game).

## Driver memory: shared TLS (driver `rp4-g77-4t`)
In SMB Wonder, Eden's GPU memory (`dumpsys meminfo`, GL mtrack) was 2.4–2.6 GB on PanVK against 0.97 GB on the
stock driver, leaving ~200 MB free. The driver's own report (`debug.mesa.panvk.debug=mem`) showed 638 MB of
per-command-buffer thread-local storage: ~2 MB for each heap half of each of Eden's ~300 live command buffers.
`4t` gives every batch one grow-only device-wide TLS buffer, as the CSF path already does: concurrent jobs use
distinct hardware thread slots, and each batch uses that buffer's per-thread stride. TLS drops to 42 MB and
GL mtrack to ~0.9 GB. fps is unchanged: BF 57.5 / 57.0 / 57.5, SM3DW map 59.89, 1-1 59.87, no hangs; FF IV hang
repro 2 of 2 OK. FF IV hang repro 3 of 3 OK and Sea of Stars' 6-min opening run clean on `4t`.
`PANVK_V7_DEV_TLS=0` restores the old behaviour.

## Fixed: crash in Sea of Stars (driver `rp4-g77-4r`)
Eden pushes descriptor sets that take 34–37 internal PanVK descriptors (a combined image-sampler counts as
2). PanVK sized push sets, and the copy it saves around internal copies and blits, at 32. The overflow corrupted
the heap and read past the thread stack (SIGSEGV in `copy_memory_to_image_raw`). `4r` sizes them for 4 internal
descriptors per Vulkan descriptor.

## Fixed: frozen picture after ~9 minutes (driver `rp4-g77-4p`)
Every PanVK session stopped presenting after about 9 minutes: Eden logged `vkAcquireNextImageKHR returned
VK_ERROR_OUT_OF_HOST_MEMORY`. Each frame the swapchain imports the compositor's release fence; the driver dup()ed
the fd and closed it only on re-import or destroy, never when the fence was waited on, reset or replaced. After
32,768 frames (~9 min at 60 fps) the process ran out of fds. `4p` closes it whenever the payload is dropped; a
12-minute FF VI soak ends at 60.0 fps with no errors. Earlier benches were all shorter than 9 minutes.

## Fixed: GPU hang found in FF IV (driver `rp4-g77-4o`)
FF IV's opening hung the GPU on `3q`–`4d` (a MALLOC_VERTEX job faulting or running past the watchdog, then
`VK_ERROR_DEVICE_LOST`); BF hit it occasionally too. Cause: the job-slot-2 compute chain. A barrier after a
copy only made the **next** batch wait; when that batch was compute too, the draws after it read buffers the copy
was still writing. `4o` carries the wait forward correctly and trims redundant dependency atoms. Result: FF IV
7 of 7 runs OK (4 with full UBO push, which used to hang most runs), no kbase hard-stops. Cost: BF 59.8 → 57.3 fps,
because the draws now really wait for Eden's ~3,000 copies per second; `4d`'s 59.8 relied on skipping that wait.
SM3DW is unaffected (map 59.92, 1-1 59.96). Details: RESULTS.md, "GPU hang investigation".

## Log
- 2026-12-09: `rp4_wfi_noevent` on more titles: Kirby 29.7 → 30.0 (Eden RP4 per-game), PM castle 21.1 → 22.5, LA 48.9 → 51.3 on Eden RP4 but kept on the official app (RP4 build freezes LA intermittently).
- 2026-12-09: Eden RP4 np4 `rp4_wfi_noevent` (drop the no-op event pair at guest WFI): SMB Wonder 55.4 → **59.9**, PBD outdoors 57.4 → **59.7** (5-min soaks, p99 16.7 ms). Both ✅.
- 2026-12-09: PanVK project round 1: atom tracer + dispatch-stack recorder found SMB Wonder's pixel slot waiting on occlusion-query copies issued at every guest WFI. Eden RP4 per-game `rp4_wfi_noquery`: SMBW 50.7 → 53.0 (moves to the Eden RP4 app), PBD every frame on vsync indoors. Driver experiments `5p`–`5t` (L2 flush skipping, direct compute deps) ≤ +0.8; global driver stays `5m`.
- 2026-12-08: Eden RP4 applet-capture fix (3 images instead of 1): Hades 56.2 → 58.2 / 57.7; LA and SMBW unchanged (GPU-bound). Render-pass tracing: LA 42 passes / 27 M px loaded per frame; lazy WFI / fragment barrier give nothing; clear-on-begin (`debug.eden.lazy_clear`) built.
- 2026-12-08: Eden RP4 build 2 (BC→ETC2/EAC transcode via etcpak): LA 49.4 (no gain; visuals OK). Build 3 adds a frame tracer (`debug.eden.trace`, `tools/edentrace/analyze.py`): guest frames every 18.9 ms median; the GPU thread spends 21 % of its time in `Composite()` waiting for GPU ticks one frame old.
- 2026-12-08: "Eden RP4" side-by-side build (`eden/` in this repo): same package code, app id suffix `.rp4`, data copied on the device. Baseline LA 49.9 (official 50.2). Setup gotcha: the copied config.ini needed `Paths\gamedirs\size=1` before the game list appeared.
- 2026-12-08: Kirby gameplay 27–29.5 (30 cap, vertex-bound); Hades CPU-bound at ~56.5; BD shaders don't spill (FMA-bound), 53.9.
- 2026-12-08: `5m` native subgroup shuffle: BLANC 27 → 52; regression set clean. LA on PanVK `5m` 39.6 vs stock 50 (stays on stock). Pokémon Let's Go controller screen unresolved.
- 2026-12-08: `5k` (spill reserve 8 → 4): Animal Crossing 18.2 → 30.0 (game cap); regression set clean. FF VII at native rates. Hades: stock 36 vs PanVK 57.
- 2026-12-08: First survey of 15 new titles (FF I/II/III/V/VII/VIII, Cat Quest, BLANC, Hades, Kirby, Paper Mario TOK, Pokémon Let's Go, Octopath, Animal Crossing, LEGO Horizon). `5i` fixes a PanVK compiler crash in Paper Mario. Found the global speed limit left at 200 %; restored to 100 %, SMB Wonder gets a per-game 200 %.
- 2026-12-08: LA flashing traced to async GPU emulation (both drivers); per-game fix, 0 flashes, 48.75 fps. Started copying 16 new titles from the laptop and Nextcloud.
- 2026-12-08: Paper Mario TOK and Pokémon Let's Go unblocked: held presses (`pad.sh`) instead of `input keyevent` taps; Let's Go needs a single right Joy-Con. PM goes to the stock driver (26 vs PanVK 12 + black frames). `5n` = `5m` + three off-by-default PanVK diagnostics (per-shader dispatch log, dispatch skip, native GPU-only BOs).
- 2026-12-08: FF I–III gameplay: 59.96 walking in all three (battles 59.05–59.11). `kbname.sh` now focuses the swkbd field, types, taps the full-screen IME's DONE, then Submit; the remaining names use Y (Suggested Names).
- 2026-12-08: Animal Crossing new game played through to the island (name, birthday, character via held presses; the game's own keyboard). Island walking 29.96 (30 cap, GPU 76 %).
- 2026-12-08: Hades re-diagnosed as GPU-bound: the in-process sampler shows `CPUCore_0` 98 % in guest code with 42 % on a single PC (spin-wait); at 0.5x it holds 59.77. Logging off (`*:Critical`): no change.
- 2026-12-08: `5o` = `5n` + `debug.mesa.pan.vs.out.temps` (off by default). Kirby vertex spills unchanged with it (2,664 vs 2,666), 29.81. Global driver stays `5m`.
- 2026-12-08: SMB Wonder re-checked: 0.5x gives 59.8 (1.0x 47.85, GPU 77 % at a steady 836 MHz per the Mali sysfs `clock` node), so it's GPU-throughput-bound, not latency-bound. Hardware-counter cycle totals undercount in this game (GPU powers down between frames under `coarse_demand`).
- 2026-12-08: Link's Awakening at 0.5x (diagnostic only, stock + stockpin + async off): 57.39 (GPU 41 %) vs 50.2 at 1.0x. Partly GPU-bound, with a second non-GPU limit just under 60.
- 2026-12-08: `fast_gpu_time=1`: SMB Wonder 47.8 → 50.1 (per-game ini), Hades / Paper Mario unchanged, Kirby worse (25.8). Paper Mario vsync / async-presentation / GPU-accuracy variants: no gain. `LIBRARY.md`: every laptop + Nextcloud title is on the device.
- 2026-12-08: Paper Mario 25.7 → **30.0**: the stock driver's only cached host memory type is non-coherent, so VMA put Eden's download staging in uncached memory. `Stock-Mali-bigcore-pin-4` reports the cached type as coherent and invalidates the GPU-written ranges when Eden observes the submit's timeline value. Also: `debug.stockpin.prof` sampler in the shim, `tools/gtl/gaps.py`.
- 2026-12-08: Paper Mario hangs after the opening dialogue on NCE (`CPUCore_0` loops in `GuestAccessFaultSignalHandler` → `InvalidateNCE`; same without the shim fix). Per-game `cpu_backend=0` (Dynarmic) gets through to the festival town: opening 29.95, town 27.6–29.1.
- 2026-12-08: `pin-4` on LA: 49.72 (no change; LA stays on `pin-2`). Kirby on the stock driver crashes in `libGLES_mali.so` ~45 s in, with or without the shim. LA Mailbox 49.67, FIFO-relaxed 49.54 (FIFO 50.2).
- 2026-12-08: LA profile: a serial chain (Eden GPU thread 3.1 ms, guest 3.0, driver submit 2.8, recording 1.75, GPU 12 per frame), no stage saturated. Shim mask `ff` 42.8, `70` 50.1. Closing it needs Eden-side changes (indirect-draw macro fallback, BCn decode, texture-cache churn).
- 2026-12-08: Owner decision: keep 720p for every title. The 0.75x exception (Hades 59.8, SMB Wonder 59.7, Kirby 30.0) was declined.
- 2026-12-07: `5h`: query resets folded into the render pass (Eden resets inside passes, each one split the pass). SMB Wonder 48.3, BF 59.96, BD 51.8; regression set clean. Device dropped off USB at 23:39.
- 2026-12-07: `5f` (consecutive dispatches share a kernel atom) and `5g` (occlusion-query begin without its own atom): SMB Wonder 43.9 → 46.9. `5d` regression set: BF 59.77 / 59.76, SM3DW 59.96, BD 49.0, sweep titles 59.2–60 (FF VI's 20 s sweep window catches the same load hitch on every build).
- 2026-12-07: `5b` batched kbase job submission (ioctls 22 K/s → 1.3 K/s) and `5d` UBO-push copy cache. SMB Wonder on PanVK 43.1 → 43.9, now ahead of stock (42.2); per-game override dropped. Sweep on `5d` running.
- 2026-12-07: PanVK `rp4-g77-4x`: constant texture handles read from FAU (fewer moves per texture fetch). Goose on PanVK 55 → 57.6, BF ~57.5, no regressions.
- 2026-12-07: `stockpin` shim (stock driver + big-core pinning) and per-game driver configs. Goose 59.96 ✅, LA 47.3, SMB Wonder 42.2.
- 2026-12-07: Regression sweep on `5a`: SM3DW, ANIMAL WELL, Celeste, FF IV, FF VI, Sea of Stars, Stardew, Alto all 59.6–60 with correct rendering.
- 2026-12-07: `tools/gtl` + in-driver profiler. `4z` (ION upload buffers uncached, no per-submit clean): BF 59.0. `5a`: UBO push bulk reads. LKBC at 200 %: GPU-bound at 31–35.
- 2026-12-07: Speed-limit lever: Tinykin passes (59.8, stock + `stockpin`, per-game 200 %). Pokémon BD 30 → 47–49 (PanVK, per-game 200 %).
- 2026-12-07: Survey done. Tinykin is 30-capped by the game (needed its update; Eden now applies `updates/`). Goose: PanVK 55, stock 58.75.
- 2026-12-07: Link's Awakening: stock driver does 43.7 in the village vs PanVK 37.2; both fragment-bound. Occupancy-spill experiment (`4u`/`4v`) faults; parked.
- 2026-12-07: Link's Awakening: Mabe Village 37.2 fps (GPU-bound, ~18 ms GPU per frame); interiors ~59. Working on it next.
- 2026-12-07: The Alto Collection passes (Adventure 59.96, Odyssey 59.89). `4t` re-checks done: FF IV 3/3 OK, Sea of Stars clean.
- 2026-12-07: Resumed: device reconnected; running the `4t` re-checks.
- 2026-12-07: Paused: the Retroid disconnected from USB, so the `4t` re-checks of FF IV (third run) and Sea of Stars are still pending. Added the `4t` Bowser's Fury screenshots (57.5 / 57.0 / 57.5).
- 2026-12-07: SMB Wonder is CPU-bound at ~34–44 fps on both drivers. `rp4-g77-4t` cuts PanVK's GPU memory from ~2.5 GB to ~0.9 GB with a device-wide TLS buffer, with no fps change elsewhere.
- 2026-12-07: Sea of Stars passes (59.8) after a driver crash fix (`rp4-g77-4r`). Little Kitty, Big City and Pokémon BD are 30 fps by design (60 needs a game patch; BD has the GPU headroom).
- 2026-12-07: FINAL FANTASY VI passes (59.9–60). Found and fixed an fd leak that froze every PanVK session after ~9 min (`rp4-g77-4p`). Next: Little Kitty, Big City.
- 2026-12-07: GPU hang root-caused and fixed (`rp4-g77-4o`): missing compute→graphics waits on job slot 2. FF IV OK; BF now 57.3 (was 59.8 with the race), SM3DW map 59.92, 1-1 59.96. Next: win BF back, continue the survey with FF VI.
- 2026-12-07: ANIMAL WELL passes (59.96). FF IV found the GPU hang above; driver builds `3r`–`4d` while hunting it.
- 2026-12-06: Celeste and Stardew Valley pass at 60 on `rp4-g77-3q`. Next: ANIMAL WELL.
- 2026-12-06: `rp4-g77-3q`. Semaphore waits now go to the GPU (PanVK used to block the CPU inside `vkQueueSubmit()` on extra waits); atom allocation is O(n). BF 58.6 → 59.8; SM3DW + BF done.
- 2026-12-06: Library added to the goal. Key check done for all 15 titles. SM3DW and BF are at the numbers above with
  the 3-job-slot JM scheduler (`rp4-g77-3j`).
- 2026-12-08: Eden RP4 clear-on-begin: LA +1.5 fps but freezes 5 of 12 runs (guest null call; logged with a new NCE fault logger); kept off.
- 2026-12-08: Hades 56 → ~59.5 with Eden RP4 per-game clear-on-begin (`rp4_lazy_clear`); 5-min soak 59.66, no guest faults, visuals identical.
- 2026-12-08: Hades 60 (59.8, p99 16.7 ms): Eden RP4 per-game lazy WFI (84 → 14 passes per frame) + clear-on-begin; no change on Kirby / PM.
- 2026-12-09: PBD 52.7–54.0 → 57.2–58.0 with Eden RP4 per-game clear-on-begin (lazy WFI no effect); no guest faults.
- 2026-12-09: Owner decisions: MK8D and LEGO Horizon are out of scope (no newer keys); for games that are 30 fps on Switch (Kirby, Paper Mario) a steady 30 is the target.
