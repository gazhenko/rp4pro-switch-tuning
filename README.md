# Switch games at 60 fps on a Retroid Pocket 4 Pro

This project tries to get Nintendo Switch games running at full speed on a
**Retroid Pocket 4 Pro**, a ~$200 Android handheld (MediaTek Dimensity 1100, Mali-G77 GPU, 8 GB RAM), using the
**Eden** emulator, without lowering the resolution.

Explore the [interactive benchmarks and gameplay demos](https://rp4p.gazhenko.dev) on a 3D Retroid Pocket 4 Pro. The [website](web/README.md) rebuilds daily and on every push to main.

The rules we hold ourselves to:
- **720p (1.0x handheld) for every game.** No dropping to 0.5x or 0.75x to hit a number.
- **60 fps average** for games that run at 60 on a real Switch. Games built for 30 fps need a steady 30.
- **Measure everything.** Every number below comes from a frame-time benchmark of real gameplay, with a
  screenshot to prove it rendered correctly.

*Last updated 2026-12-12, 06:30 EST. Live per-game detail is in [STATUS.md](STATUS.md) and the full experiment log is in [RESULTS.md](RESULTS.md).*

![Status table](shots/status-table.png)

## Where things stand

**30 of 36 games** hit their target at 720p and **6** are close but not there yet. Every game on the device now
has a gameplay benchmark.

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
| Zelda: Link's Awakening | **~59** (58.2 / 59.15 / 59.44; was 43.7 with flickering lights) | 60 | The lighting flicker is fixed (0 flashes and 0 broken frames in the latest recording). Two new fixes in our Eden build took it from ~57 to ~59: GPU clears are deferred until they're needed, and the emulator no longer waits for each frame to reach the screen before starting the next one, so the GPU can overlap frames. It runs with its own driver variant (more compressed render targets, more GPU work queues). The last ~1 fps is GPU pixel work at 720p. |
| Metroid Prime Remastered | **60** walking, **~53** in morph ball (was 31) | 60 | The out-of-memory restarts are fixed in our Eden build. The morph ball's glow uses a GPU feature (transform feedback) the Mali driver has to emulate; a new driver variant (`6i`) spreads that work across the whole GPU. The last ~7 fps are extra waits the driver adds around each use of it. A re-check on a fresh save gave the same 52.7–53. Further driver and Eden switches aimed at those waits stayed within run-to-run noise, so none were kept. Play it in the RP4 build. |
| Mario Kart 8 Deluxe | **~60** in time-trial ghost replays, **~51** in Grand Prix races (was 28–47) | 60 | Used to need newer Switch keys; with updated keys it boots and races in the RP4 build. The game picks 30 or 60 fps from how long it measures the GPU taking per frame. Eden's "fast GPU time" option (now set to High for this game) makes that reading near zero, so it stays in 60 fps mode far more often. A new repeatable benchmark (replaying a staff ghost in time trial) went from 30–46 to 58.3–59.9 with it. The render-pass switches that helped BotW took Grand Prix races from 47.5 to ~51 on average. Busy stretches still drop to 30 fps frames, and the GPU is only about half busy, so no single part of the system is the limit there. The overly bright white shine on the karts and road is **fixed** in our Eden build (np45): Eden declared the game's integer reflection-map outputs as floating-point, and our driver saturated them to pure white. The same fix repaired Link's Awakening's broken save thumbnail. |
| Paper Mario: The Origami King | **30** in the opening, 28–29 in town, **~28.6** in the castle (was ~20–23) | 30 | It used to crash or render black. Its game update now loads in our Eden build, which lifted the castle to about 25. The render-pass switches that helped BotW work on Arm's driver too and took the castle to ~28.6 (28.4 / 28.8), with the worst stutters cut from ~210 ms to under 100 ms. With the update, our PanVK driver only manages 10.9 there, so the game stays on Arm's driver. |
| LEGO Horizon Adventures | **~28** | 30 | Used to need newer Switch keys; with updated keys it boots and plays in the RP4 build. Our Eden fixes take it from 25.4 to 27.4 over a 60-second run, and the render-pass switches add about 0.4 more (~27.9). A GPU trace shows the GPU's pixel unit waiting on the emulator's query and copy work about 40% of the time, but the Eden switches that remove those waits stay within run-to-run noise. The compressed-render-target driver that helps BotW reaches 29–29.6 here but blows out the picture, because LEGO also uses one of those render targets as a storage image. Getting to 30 needs compression that stays correct in that case. |
| Zelda: Breath of the Wild | **~29.3** (was 15.6) | 30 | Its 1.9.0 update now renders correctly and is switched on. The noise came from the game pointing two render targets at the same image with one masked off; on Mali's tile-based GPU the masked copy wrote stale data back (v1.0.0 had the same bug, seen as a dark, hazy shrine). A CPU profile shows 1.9.0 runs in the emulator's fast native CPU mode (the old v1.0.0 couldn't, because of its memory layout), with the game's CPU cores only ~20% busy, so the GPU is the limit. Render-pass switches first built for Link's Awakening and Mario Wonder cut how often the GPU reloads its render targets: 24.1 → 28.4. Link's Awakening's compressed-render-target driver adds another ~1 fps: **29.54 / 29.09** in the shrine. The outdoor Great Plateau is next to measure. |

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
   installs next to the official app. Its fixes are switched on per game. The biggest one skips GPU
   synchronization the emulator did every time a game waited on the GPU, and that's what took Mario Wonder,
   Pokémon BD, Hades and Kirby over the line. Another streams small uniform buffers to the GPU instead of copying
   them one at a time, which took BotW from 15.6 to 20.
6. **Game patches** where the game itself is the limit, such as Bowser's Fury's handheld 30 fps cap.

Things we tried that **didn't** help, so nobody needs to retry them: VSync modes, DMA accuracy, ASTC modes, GPU
unswizzle, the Eden "Optimized" build, MediaTek's game-driver package (it's an empty stub), ADPF performance hints,
CPU spinner threads, and lowering resolution. That last one is off the table by our own rules anyway.

## What's in this repo

| Path | What it is |
|---|---|
| [STATUS.md](STATUS.md) | Per-game status with exact numbers, current driver build, and a dated log |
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
2. Let shaders finish compiling, then record frame times from Android's compositor for a fixed window of
   gameplay (usually 25–30 s), usually twice.
3. Keep the change only if fps goes up and the screenshot looks right. Driver builds also go through hang and
   long-soak tests before they become the default.

No game files, keys, firmware or save data are stored in this repository.
