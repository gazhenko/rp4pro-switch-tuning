# Switch performance at 720p on a Retroid Pocket 4 Pro

This project tries to get Nintendo Switch games running at full speed on a
**Retroid Pocket 4 Pro**, a ~$200 Android handheld (MediaTek Dimensity 1100, Mali-G77 GPU, 8 GB RAM), using the
**Eden** emulator, without lowering the resolution.

**Setting up Breath of the Wild, Metroid Prime Remastered or Mario Kart 8 Deluxe?** [Download the RP4 Pro setup kit](https://github.com/gazhenko/rp4pro-switch-tuning/releases/tag/rp4-np168b-r3) and follow the [walkthrough](docs/setup.md) to install the tested build, load the drivers and each game's profile, and check the frame rate in Kakariko, on the Frigate Orpheon and in a 150cc Grand Prix.

Explore the [interactive benchmarks and gameplay demos](https://rp4p.gazhenko.dev) on a 3D Retroid Pocket 4 Pro.
The [shared optimization tracker](https://rp4p.gazhenko.dev/#optimizations) shows where each emulator or driver change helped, where it hurt and which settings each game uses. The [website](web/README.md) rebuilds daily and on every push to main.

We check each game against three requirements.

- **720p (1.0x handheld) for every game.** No dropping to 0.5x or 0.75x to hit a number.
- **60 fps average** for games that run at 60 on a real Switch. Games built for 30 fps need a steady 30.
- **Check timing and visuals.** Measure frame times in gameplay and inspect screenshots for rendering errors.

*Last updated 2026-12-19, 10:50 EST. All **36 of 36 games** meet their 720p targets, and Breath of the Wild now holds 30 fps once the handheld is fully heat-soaked: **p90 `33.33 ms` and p95 `33.34 ms` through a continuous 15-minute hot Kakariko Road soak** (`29.69 fps`, `96.77%` of frames within two refreshes, AP `61.3 °C`, zero debug props) on promoted **Eden RP4 `np168b` + PanVK `6g-afbc-h16-distinct-ta-p99e`**. At the same temperature the previous release had dropped to 26.3–26.5 fps (p90 49.99 ms). Over a one-hour playthrough on the same route as the previous release's hour, it held **29.65 fps** (p90 `33.33 ms`, p95 `33.34 ms`) against 27.72 fps. See [current results](STATUS.md) and the [experiment log](RESULTS.md) for the latest runs.*

![Benchmark snapshot from 21:32 EST on 2026-12-17](shots/status-table.png)

## Where things stand

**36 of 36 games** hit their target at 720p in the scenes tested.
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
| Zelda: Link's Awakening | **59.5** (59.54 over three launches in Mabe Village, 0 flashes) | 43.7 with light flashes | Our Eden build (now [np162](RESULTS.md#links-awakening-on-np162-2026-12-15)) with deferred clears and a copy fence wait, plus a game-specific PanVK driver |
| Mario Kart 8 Deluxe | **58.6** ([58.58 over a one-hour 150cc Grand Prix soak with the fan at 100%](RESULTS.md#the-confirmation-fan-at-100-on-the-planned-route-60-of-60-minutes), p90 at 16.7 ms in all 60 minutes); 59.8 over five minutes of 50cc Mario Kart Stadium | wouldn't decrypt (needed newer keys) | Our Eden build ([np168b](RESULTS.md#mario-kart-8-deluxe-full-cups-and-a-one-hour-grand-prix-soak-on-np168b-2026-12-20)) queues shared-memory requests and runs the game threads at higher priority; PanVK [`p99g-mk8`](RESULTS.md#timing-and-audio-threads-on-the-little-cores-p99g-mk8) keeps them on the big cores and moves the timing and audio threads to the little ones. The fan at full speed keeps `cpu7` from throttling on the lava tracks. In the [setup kit](docs/setup.md) |
| Metroid Prime Remastered | **59.9** ([59.92 over a one-hour Frigate soak](RESULTS.md#metroid-prime-remastered-deep-frigate-hot-runs-and-a-one-hour-soak-on-np168b-and-p99e-2026-12-20), p90/p95/p99 at 16.7 ms in all 60 minutes) | 31 in morph ball, ~53 on `6i` | [PanVK `6g-afbc-h16-distinct-ta`](RESULTS.md#metroid-prime-remastered-on-the-frigate-2026-12-15) fixes Mali-G77 `RAW_THREAD_FEATURES` decoding and splits Valhall v9 JM 1D/2D compute jobs across all 9 shader cores (`JS2_ACTIVE` 7.67 → 1.70 ms/f), plus skips redundant direct-GS barrier fills; it now runs on BotW's Eden `np168b` + `p99e` |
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
| Zelda: Breath of the Wild | **29.7–30.0** (p90 **33.33 ms** / p95 **33.34 ms** at thermal steady state: 29.65 fps over a one-hour playthrough on the previous hour's route, 29.69 fps over a 15-minute hot Kakariko Road soak and 29.85 over a pre-heated 120 s road run; 29.98 at Impa’s gate and 30.01 in the forest on promoted `np168b` + `distinct-ta-p99e`) | 15.6 | [Eden RP4 `np168b` + PanVK `6g-afbc-h16-distinct-ta-p99e`](RESULTS.md#botw-thermal-steady-state-p90-30-fps-on-np168b-and-p99e-2026-12-19) keep BotW at 30 once the handheld is heat-soaked (a 120 s hot road run went from 25.59 to 29.85 fps, p90 49.99 → 33.33 ms): PanVK follows the real big-core clock and moves the critical threads off a throttled `cpu7`, gathers pushed uniforms on the GPU (0 CPU copies) and skips needless kbase flushes; Eden hands work to the Vulkan worker in 32-draw chunks and trims per-draw GPU-thread work. Builds on the [`np167` + `p99c` release](RESULTS.md#botw-p99-30-fps-locked-across-all-scenes-and-60-s-kakariko-soak-2026-12-18) (lockless present, burst-immune VSync PLL, descriptor dedup, safe `SKIP_CACHE_END`) |
| Paper Mario: The Origami King | **30.0** (29.96 over three walks in the castle courtyard) | 12 with black frames on our driver; crashed on an earlier build | Arm's stock driver with our shim and cached memory fix, then [our Eden build np162](RESULTS.md#paper-mario-castle-courtyard-on-np162-2026-12-15) with fixes to the native CPU mode |
| LEGO Horizon Adventures | **30.8** (30.36 and 31.16 on the saved profile; 31.07 over five walks) | wouldn't decrypt (needed newer keys), then ~27.6 | [The Distinct driver build](RESULTS.md#lego-horizon-on-the-distinct-driver-2026-12-15) that BotW uses; frames taking three refreshes fell from 18.4% to 3.6%. Only the prologue is tested |
| Pokémon: Let's Go, Pikachu! | **30.0** | stuck at the controller screen | Set the controller to a single right Joy-Con |
| Octopath Traveler · FINAL FANTASY VIII Remastered | **30** | 30 | Nothing |
| FINAL FANTASY VII | native rates | same | Runs at the original game's rates (30 field, ~15 battle) |

## Demo videos

Short 720p gameplay clips recorded on the device, with Eden's live FPS counter in the corner. All are under 10 MB.
All **36 of 36** passing games have a clip. The full list is in [demos/README.md](demos/README.md).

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
<tr>
<td align="center" width="50%"><a href="demos/links-awakening.mp4"><img src="demos/thumbs/links-awakening.jpg" width="400" alt="Zelda: Link's Awakening gameplay on the RP4 Pro"></a><br><b>Zelda: Link's Awakening</b><br>59.4 fps while recording · <a href="demos/links-awakening.mp4">▶ watch</a></td>
<td align="center" width="50%"><a href="demos/botw.mp4"><img src="demos/thumbs/botw.jpg" width="400" alt="Zelda: Breath of the Wild gameplay on the RP4 Pro"></a><br><b>Zelda: Breath of the Wild</b><br>29.8 fps (30 fps game) while recording · <a href="demos/botw.mp4">▶ watch</a></td>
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
