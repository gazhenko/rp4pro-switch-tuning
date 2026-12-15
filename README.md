# Switch performance at 720p on a Retroid Pocket 4 Pro

This project tries to get Nintendo Switch games running at full speed on a
**Retroid Pocket 4 Pro**, a ~$200 Android handheld (MediaTek Dimensity 1100, Mali-G77 GPU, 8 GB RAM), using the
**Eden** emulator, without lowering the resolution.

Explore the [interactive benchmarks and gameplay demos](https://rp4p.gazhenko.dev) on a 3D Retroid Pocket 4 Pro.
The [shared optimization tracker](https://rp4p.gazhenko.dev/#optimizations) shows where each emulator or driver change helped, where it hurt and which settings each game uses. The [website](web/README.md) rebuilds daily and on every push to main.

We check each game against three requirements.

- **720p (1.0x handheld) for every game.** No dropping to 0.5x or 0.75x to hit a number.
- **60 fps average** for games that run at 60 on a real Switch. Games built for 30 fps need a steady 30.
- **Check timing and visuals.** Measure frame times in gameplay and inspect screenshots for rendering errors.

*Last updated 2026-12-14, 21:30 EST. The snapshot below is from 2026-12-14, 21:30 EST and includes BotW's np161 results. More np161 walks on the Distinct driver are running on the device now. See [current results](STATUS.md) and the [experiment log](RESULTS.md) for the latest runs.*

![Benchmark snapshot from 21:30 EST on 2026-12-14](shots/status-table.png)

## Where things stand

**30 of 36 games** hit their target at 720p in the scenes tested. The other **6** remain below target.
Every game on the device has a gameplay benchmark.

For comparison, Reddit and the community compatibility sheets mostly report this device running heavy Switch games
at 0.5x to 0.75x resolution, often with crashes. Every heavy game we could find a report for now runs as well or
better here, at full 720p.

### 60 fps games

| Game | Now (720p) | Where we started | What it took |
|---|---|---|---|
| Super Mario 3D World | **60.0** | 25.2 | Emulator settings, then our tuned GPU driver |
| Bowser's Fury | **59.9** | 26.6 (30 fps cap in handheld) | A game patch that removes the handheld 30 fps cap, plus driver work |
| Super Mario Bros. Wonder | **59.9** | 35.8 | Driver work, then fixes in our own Eden build |
| Super Mario Odyssey | **59.9** | 59.9 on first run | Nothing; ran at 60 out of the box (opening kingdom so far) |
| Hades | **60.0** | 36.0 | Fixes in our own Eden build, plus its game update (now applied) |
| Hollow Knight: Silksong | **59.5** | 59.5 on first run | Nothing; new on the device, ran at 60 on our Eden build and current driver |
| Pokémon Brilliant Diamond | **59.7** | 30 (game's own cap) | Lifted the cap with the speed-limit trick (below), then Eden fixes |
| Tinykin | **59.8** | didn't boot, then 30 | Installed its update; speed-limit trick |
| Untitled Goose Game | **59.9** | 55.6 | Arm's stock driver with our CPU-pinning shim |
| Sea of Stars | **59.8** | crashed after ~4 min | Fixed a driver crash |
| FINAL FANTASY IV | **59.8** | GPU hang in the opening | Fixed a driver synchronization bug |
| FINAL FANTASY VI | **60.0** | froze after ~9 min | Fixed a driver file-descriptor leak |
| BLANC | **51.6** | 27.3 | Driver support for a GPU instruction it leaned on (it's a 30 fps game on Switch) |
| FINAL FANTASY I, II, III, V · Cat Quest · ANIMAL WELL · Celeste · Stardew Valley · The Alto Collection | **59–60** | 60 on first run | Nothing |

### 30 fps games (running at their built-in cap)

| Game | Now (720p) | Where we started | What it took |
|---|---|---|---|
| Kirby and the Forgotten Land | **30.0** | crashed on stock driver, 29.4 on ours | Our driver, then an Eden fix |
| Animal Crossing: New Horizons | **30.0** | crashed on stock driver, 18 on ours | A driver change for how shaders use memory |
| Little Kitty, Big City | **29.9** | 29.9 | Nothing needed for 30 |
| Zelda: Tears of the Kingdom | **29.8** | 25.4 (21.9 on the very first walk) | Our Eden fixes switched on for it (streamed uniform buffers, skipped GPU syncs, and the render-pass switches that cut how often the GPU reloads its render targets); it stays at 30 apart from rare hitches |
| Pokémon: Let's Go, Pikachu! | **30.0** | stuck at the controller screen | Set the controller to a single right Joy-Con |
| Octopath Traveler · FINAL FANTASY VIII Remastered | **30** | 30 | Nothing |
| FINAL FANTASY VII | native rates | same | Runs at the original game's rates (30 field, ~15 battle) |

### Still being worked on

| Game | Now (720p) | Target | What's in the way |
|---|---|---|---|
| Zelda: Link's Awakening | **59.07** in Mabe Village | 60 | [Two 30-second walks](RESULTS.md#mabe-village-on-np62-2026-12-12) averaged 59.07 fps on np62. The saved profile keeps the deferred clears, copy fence wait and game-specific PanVK driver. Earlier np47 walks averaged 59.42 fps. The previous recording had no detected flashes or broken frames. |
| Metroid Prime Remastered | **60** walking, **~53** in morph ball (was 31) | 60 | The out-of-memory restarts are fixed in our Eden build. The morph ball's glow uses a GPU feature (transform feedback) the Mali driver has to emulate; a new driver variant (`6i`) spreads that work across the whole GPU. The last ~7 fps are extra waits the driver adds around each use of it. A re-check on a fresh save gave the same 52.7–53. Further driver and Eden switches aimed at those waits stayed within run-to-run noise, so none were kept. Play it in the RP4 build. |
| Mario Kart 8 Deluxe | **59.77** in Grand Prix, **58.62** in a staff ghost replay on previous settings | 60 | [Five minutes across four launches](RESULTS.md#grand-prix-on-eden-rp4-np138-2026-12-13) on Mario Kart Stadium with 12 karts. Queuing requests for shared memory raised the average from 59.45 to 59.77 fps. Missed refreshes fell from 170 to 75. The longest frame fell from 633 to 67 ms. The CPU averaged 1.48 °C warmer. The reflection fix remains enabled. |
| Paper Mario: The Origami King | **29.88** on the castle approach | 30 | The [castle route](RESULTS.md#paper-mario-courtyard-and-native-stores-2026-12-12) on np66 averaged 29.88 fps. The stationary text box measured 29.98 fps separately. The native CPU interpreter now handles two store instructions that failed on this route. |
| LEGO Horizon Adventures | **28.41** in the prologue | 30 | [Five walks on the current release](RESULTS.md#lego-horizon-socket-polling-and-wake-delays-2026-12-13) averaged 28.41 fps, ranging from 27.01 to 29.06. The frame rate follows how quickly Eden’s GPU thread gets a CPU after it wakes. Eden’s placeholder event descriptor makes a game thread poll a socket thousands of times a second. A working one removed that busy loop and ran about 5 °C cooler but averaged 26.84 fps over two walks, so it stays out of the release. [Sixteen more walks](RESULTS.md#lego-horizon-parked-cores-and-the-all-cores-request-2026-12-13) tied the slow ones to the kernel parking two CPU cores. Asking the device to keep all cores on gave 28.71–29.06 fps over three walks, and with that request the working event descriptor no longer costs frame rate. LEGO work is paused while BotW comes first. Highlights were lost with the faster compressed render targets, so this game stays on PanVK 5m. |
| Zelda: Breath of the Wild | **29.96** in the forest, **26.40** at Impa’s gate, **27.47** on Kakariko’s main road | 30 | Version 1.9.0 runs with native CPU execution (NCE). [Four walks on np81](RESULTS.md#kakariko-frame-waits-2026-12-12) put 79.2% of frames on time. Frames lasting at least four refreshes fell from 40 to 10 over 80 seconds. The [gate](RESULTS.md#botw-in-kakariko-village-2026-12-12) and [forest](RESULTS.md#botw-on-the-restored-release-2026-12-12) measurements predate the change. [More Kakariko tests](RESULTS.md#kakariko-graphics-uniforms-2026-12-12) measured 27.39 fps with uniform reuse and 27.36 without it. [Scene and depth passes](RESULTS.md#kakariko-gpu-time-by-render-area-2026-12-12) lead the measured vertex workload. [Batching the commands](RESULTS.md#kakariko-command-processing-2026-12-12) showed no gain. [A driver test](RESULTS.md#kakariko-shader-constant-writes-2026-12-12) showed 79.9% on time with either method of writing shader constants. A [vertex shader trial](RESULTS.md#kakariko-vertex-shader-constants-2026-12-12) reached 28.52 fps on the road. [Longer tests](RESULTS.md#kakariko-temperature-limits-and-nightly-builds-2026-12-13) hit the temperature limit. [A check on np112](RESULTS.md#kakariko-check-on-eden-rp4-np112-2026-12-13) measured 27.64 fps on the same road with NCE and the original 6g driver. The [np130 check](RESULTS.md#kakariko-on-eden-rp4-np130-2026-12-13) measured 27.16 fps. In [four vertex shader driver tests on np130](RESULTS.md#kakariko-vertex-shader-tests-on-np130-2026-12-13), the best reached 28.41 fps in front of the shops, but the temperature limit stopped its longer test. The current driver averaged 27.60 fps there and stays in place. [Two np138 walks](RESULTS.md#kakariko-on-eden-rp4-np138-2026-12-13) averaged 27.50 fps. [Selecting vertex constants by draw size](RESULTS.md#kakariko-vertex-constants-by-draw-size-2026-12-13) averaged 27.88 versus 27.44 fps over four walks, but the device ran hotter, so it stays off. [Writing buffer uploads from the CPU](RESULTS.md#writing-buffer-uploads-from-the-cpu-2026-12-13) measured 27.27 and 27.39 fps against 27.16, so it stays off too. [Thread sampling](RESULTS.md#kakariko-thread-sampling-and-game-thread-scheduling-2026-12-13) shows Eden’s GPU thread needs about 29 ms of CPU per frame while the GPU is 92–94% busy, and a [probe](RESULTS.md#kakariko-compute-dispatches-and-the-passes-they-interrupt-2026-12-13) found no compute work that could move out of its render pass. [Keeping all cores on and every CPU clock at its top step](RESULTS.md#kakariko-with-all-cores-in-use-and-cpu-clocks-at-the-top-step-2026-12-13) measured 27.44 fps against 27.34 and 27.14 without it. The GPU needs 33.3–34.1 ms per frame at its top clock, just over the 33.3 ms a 30 fps frame allows, so the road is limited by GPU work, not CPU speed. [A replay of a saved Kakariko trace](RESULTS.md#kakariko-fragment-waits-on-buffer-uploads-2026-12-14) shows buffer uploads waiting on GPU work that never reads them. Removing those waits, plus the ones on image downloads and compute work, would save at most 12.5% of GPU time per frame (36.16 → 31.64 ms, against the 33.33 ms budget). The test builds that do this have been reviewed three times. np154 also tests leaving out the image downloads BotW makes each frame, or copying each one once. In the replay, letting vertex work skip waiting for those downloads would save up to 3.8% on its own. That change was built as [np157 and a trial PanVK driver](RESULTS.md#np157-and-a-trial-driver-the-vertex-job-does-not-wait-for-a-download). Its first runs on the road showed no gain on their own (27.46 fps against 27.14 and 28.44 with everything off). They did show that BotW renders five small images each frame and reads them back, and Eden makes the GPU finish and wait for each batch. Switching those read-backs off reaches about 30 fps but removes the grass, so that can't ship. np158 keeps the read-backs but writes them back about a frame late, without the wait. It kept the picture intact but measured 27.56, 27.39 and 26.69 fps against 27.29 and 27.34 for the controls, and GPU work stayed at 32.9 ms a frame, so those waits are not the limit. [np159](RESULTS.md#kakariko-with-cached-uniforms-and-the-distinct-driver-2026-12-14) keeps Eden's uniform stream in CPU-cached memory. That cut the driver's CPU thread from 22.6 to 16.3 ms a frame, but the walk measured 27.09 fps. A driver that puts vertex constants in registers cut GPU work from 32.8 to 29.1 ms a frame and measured 27.79, 27.79 and 28.06 fps, against 26.91–28.44 for six walks on the release. About 18% of frames still miss their slot whichever GPU or CPU work is removed, so no single stage sets the rate. Traced walks found Eden's GPU thread asleep about 150 ms of every second, mostly waiting while Eden's fence thread held the texture and buffer cache locks to copy read-back pixels out of uncached memory. [np161](RESULTS.md#np161-read-backs-in-memory-the-cpu-can-cache) puts those read-backs in memory the CPU caches, which cut that lock time from 69 to 14 ms per second. It measured 27.64 and 27.74 fps against 27.51 and 27.24 without it, a gap smaller than the spread between launches, and the road is again limited by 32.7 ms of GPU work a frame. Repeats on the Distinct driver are running now. |

## Demo videos

Short 720p gameplay clips recorded on the device, with Eden's live FPS counter in the corner. All are under 10 MB.
More are added as games pass. The full list and the queue are in [demos/README.md](demos/README.md).

Click a thumbnail to open the video.

<table>
<tr>
<td align="center" width="50%"><a href="demos/sm3dw.mp4"><img src="demos/thumbs/sm3dw.jpg" width="400" alt="Super Mario 3D World gameplay on the RP4 Pro"></a><br><b>Super Mario 3D World</b><br>59.9 fps while recording · <a href="demos/sm3dw.mp4">▶ watch</a></td>
<td align="center" width="50%"><a href="demos/bowsers-fury.mp4"><img src="demos/thumbs/bowsers-fury.jpg" width="400" alt="Bowser's Fury gameplay on the RP4 Pro"></a><br><b>Bowser's Fury</b><br>58.1 fps while recording · <a href="demos/bowsers-fury.mp4">▶ watch</a></td>
</tr>
<tr>
<td align="center" width="50%"><a href="demos/smb-wonder.mp4"><img src="demos/thumbs/smb-wonder.jpg" width="400" alt="Super Mario Bros. Wonder gameplay on the RP4 Pro"></a><br><b>Super Mario Bros. Wonder</b><br>59.3 fps while recording · <a href="demos/smb-wonder.mp4">▶ watch</a></td>
<td align="center" width="50%"><a href="demos/super-mario-odyssey.mp4"><img src="demos/thumbs/super-mario-odyssey.jpg" width="400" alt="Super Mario Odyssey gameplay on the RP4 Pro"></a><br><b>Super Mario Odyssey</b><br>59.7 fps while recording · <a href="demos/super-mario-odyssey.mp4">▶ watch</a></td>
</tr>
<tr>
<td align="center" width="50%"><a href="demos/metroid-prime-remastered.mp4"><img src="demos/thumbs/metroid-prime-remastered.jpg" width="400" alt="Metroid Prime Remastered gameplay on the RP4 Pro"></a><br><b>Metroid Prime Remastered</b><br>59.1 fps while recording (walking) · <a href="demos/metroid-prime-remastered.mp4">▶ watch</a></td>
<td align="center" width="50%"><a href="demos/hades.mp4"><img src="demos/thumbs/hades.jpg" width="400" alt="Hades gameplay on the RP4 Pro"></a><br><b>Hades</b><br>59.8 fps while recording · <a href="demos/hades.mp4">▶ watch</a></td>
</tr>
<tr>
<td align="center" width="50%"><a href="demos/pokemon-brilliant-diamond.mp4"><img src="demos/thumbs/pokemon-brilliant-diamond.jpg" width="400" alt="Pokémon Brilliant Diamond gameplay on the RP4 Pro"></a><br><b>Pokémon Brilliant Diamond</b><br>56.0 fps while recording · <a href="demos/pokemon-brilliant-diamond.mp4">▶ watch</a></td>
<td align="center" width="50%"><a href="demos/kirby-forgotten-land.mp4"><img src="demos/thumbs/kirby-forgotten-land.jpg" width="400" alt="Kirby and the Forgotten Land gameplay on the RP4 Pro"></a><br><b>Kirby and the Forgotten Land</b><br>30.0 (30 fps game) fps while recording · <a href="demos/kirby-forgotten-land.mp4">▶ watch</a></td>
</tr>
<tr>
<td align="center" width="50%"><a href="demos/totk.mp4"><img src="demos/thumbs/totk.jpg" width="400" alt="Zelda: Tears of the Kingdom gameplay on the RP4 Pro"></a><br><b>Zelda: Tears of the Kingdom</b><br>30.0 fps (30 fps game) while recording · <a href="demos/totk.mp4">▶ watch</a></td>
<td align="center" width="50%"><a href="demos/untitled-goose-game.mp4"><img src="demos/thumbs/untitled-goose-game.jpg" width="400" alt="Untitled Goose Game gameplay on the RP4 Pro"></a><br><b>Untitled Goose Game</b><br>58.8 fps while recording · <a href="demos/untitled-goose-game.mp4">▶ watch</a></td>
</tr>
</table>

Recording on the device itself costs about 1–4 fps in the heavier games, so the clips can read a little lower than
the benchmark numbers above.

## How we got here

1. **Emulator settings.** Tuning Eden's options and the device's performance mode took Super Mario 3D World from
   25 to the mid-50s. Most other settings made no difference.
2. **An open-source GPU driver.** Arm's own driver hit a ceiling, so we ported **PanVK** (Mesa's open-source Mali
   driver) to work with Eden on this device. Then we tuned it for the G77 over dozens of builds: how GPU jobs are
   scheduled, how shaders are compiled, and how memory is used. That got Super Mario 3D World to a locked 60 and
   fixed crashes and hangs in several games. The current build is `rp4-g77-5m`.
3. **The stock driver where it's better.** A few games run faster on Arm's driver. A small shim (`stockpin`)
   keeps that driver and pins the emulator to the fast CPU cores, and per-game configs pick the best driver for
   each game.
4. **The speed-limit trick.** Some games cap themselves at 30 fps by waiting two screen refreshes per frame. Setting
   Eden's speed limit to 200% for those games makes them draw 60 frames a second while gameplay still runs at
   normal speed. We checked this against dialog and walking timing.
5. **Our own Eden build ("Eden RP4").** Once settings and the driver were tapped out, we built a modified Eden that
   installs next to the official app. Some changes apply by default. Others need a per-game setting.
   Skipping redundant GPU events helped Mario Wonder, Pokémon Brilliant Diamond and Kirby reach their
   targets. Keeping render passes open helped Hades but slowed Link’s Awakening. Streaming small uniform
   buffers took an early BotW test from 15.6 to 20 fps.
6. **Game patches** where the game itself is the limit, such as Bowser's Fury's handheld 30 fps cap.

Things we tried that **didn't** help, so nobody needs to retry them: VSync modes, DMA accuracy, ASTC modes, GPU
unswizzle, the Eden "Optimized" build, MediaTek's game-driver package (it's an empty stub), ADPF performance hints,
CPU spinner threads, and lowering resolution. That last one is off the table by our own rules anyway.

## What's in this repo

| Path | What it is |
|---|---|
| [STATUS.md](STATUS.md) | Per-game status with exact numbers, current driver build, and a dated log |
| [OPTIMIZATIONS.md](OPTIMIZATIONS.md) | Shared emulator and driver changes, rollout, measured gains and tradeoffs across games. [Filter by game or layer](https://rp4p.gazhenko.dev/#optimizations) |
| [RESULTS.md](RESULTS.md) | Every experiment, one entry per run, with the change and the result |
| [LIBRARY.md](LIBRARY.md) | Which games and updates are on the device and where they came from |
| [demos/](demos/) | Shareable gameplay clips |
| [panvk/](panvk/) | Patches for the tuned PanVK driver. `0003-rp4-g77-perf-cumulative.patch` is the full current driver, and the README explains each change |
| [eden/](eden/) | The Eden RP4 changes, with a README explaining each one and how to turn it on |
| `configs/` | Eden config snapshots, plus per-game configs for the official app (`per-game/`) and Eden RP4 (`per-game-rp4/`) |
| `patches/` | Game patches (`.pchtxt`), e.g. Bowser's Fury's 60 fps handheld patch |
| `harness/` | Scripts run from a Mac over `adb`: launch a game, drive it to a test scene with controller input (`pad.sh`), benchmark it (`bench.py`), record demos (`pack_demo.sh`), and share the device between work threads (`devlock.sh`) |
| `tools/` | Profilers and helpers: Mali hardware counters (`malicnt`), GPU/CPU timelines (`gtl`), an Eden frame tracer (`edentrace`), and the `stockpin` shim |
| `results/`, `shots/` | Raw benchmark data (every frame time of every run) and screenshots |

## How we measure

1. Change one thing (a setting, a driver build, an Eden fix), launch the game, and drive it to the same test scene
   with scripted controller input.
2. After loading, record frame times from Android's compositor for a fixed window of gameplay, usually
   25–30 seconds, and repeat. The current timer discards the initial frame history and keeps long pauses.
   Earlier records used the previous timer. See [the timing correction](RESULTS.md#mk8d-driving-windows).
3. Keep the change only if fps goes up and the screenshot looks right. Driver builds also go through hang and
   long-soak tests before they become the default.

No game files, keys, firmware or save data are stored in this repository.
