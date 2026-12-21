# Breath of the Wild, Metroid Prime Remastered and Mario Kart 8 Deluxe on the Retroid Pocket 4 Pro

**[Download RP4-Pro-BotW-Metroid-MarioKart-np168b-r3.zip (44 MB)](https://github.com/gazhenko/rp4pro-switch-tuning/releases/download/rp4-np168b-r3/RP4-Pro-BotW-Metroid-MarioKart-np168b-r3.zip)** on your Retroid Pocket 4 Pro. This is the only download you need from this release.

One Eden RP4 build, two PanVK drivers and a settings profile for each game, at 1× handheld (720p):

| Game | Target | What we measured |
|---|---|---|
| The Legend of Zelda: Breath of the Wild (1.9.0) | 30 FPS | 29.65 FPS over a one-hour playthrough in and around Kakariko from a cold start, 90% and 95% of frames at 33.3 ms ([card](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/shots/botw-np168b-p99e-1h-matched.png)) |
| Metroid Prime Remastered (1.0.0) | 60 FPS | 59.92 FPS over a one-hour soak in the Frigate Orpheon's last Morph Ball room, 90%, 95% and 99% of frames at 16.7 ms ([card](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/shots/mpr-np168b-p99e-1h-soak.png)) |
| Mario Kart 8 Deluxe (1.0.0) | 60 FPS | 58.58 FPS over a one-hour 150cc Grand Prix soak through four cups with the fan at full speed, 90% and 95% of frames at 16.7 ms, and 90% at 16.7 ms in every minute ([card](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/shots/mk8d-np168b-p99g-mk8-fan100-1h-soak-full-route.png)) |

You can set this up on the handheld without a computer, root access or command-line tools.

## Before you start

The ZIP includes Eden RP4 np168b, the PanVK p99e driver (Breath of the Wild and Metroid), the PanVK p99g-mk8 driver (Mario Kart), a [Breath of the Wild profile](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/configs/botw-standalone/01007EF00011E000.ini), a [Metroid Prime Remastered profile](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/configs/mpr-standalone/010012101468C000.ini), a [Mario Kart 8 Deluxe profile](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/configs/mk8-standalone/0100152000022000.ini), an offline guide and four reference screenshots. This is a community build signed with a shared Android debug key. Get the APK and any updates directly from this project's releases.

Bring your own Switch copies of the games, your `prod.keys` file and your Switch firmware ZIP. Breath of the Wild needs its **1.9.0 update**. We tested Metroid Prime Remastered and Mario Kart 8 Deluxe as base games (1.0.0) without updates or DLC. The setup ZIP contains no games, updates, keys, firmware or saves.

**Already using the [rp4-np168b kit](https://github.com/gazhenko/rp4pro-switch-tuning/releases/tag/rp4-np168b)?** The APK and the p99e driver are the same, so skip step 1. Copy the p99g-mk8 driver (step 3) and import the Mario Kart profile (step 4).

**Used the withdrawn rp4-np168b-r2 kit?** Copy the p99g-mk8 driver (step 3), import the new Mario Kart profile (step 4) and set the fan as described under [Mario Kart 8 Deluxe](#mario-kart-8-deluxe).

**Coming from the [np162 kit](https://github.com/gazhenko/rp4pro-switch-tuning/releases/tag/botw-np162)?** Install the new APK over it in step 1; your games, saves and settings stay. Then copy the drivers (step 3) and import the new profiles (step 4).

## 1. Install Eden RP4

1. Swipe down twice on the Retroid. Select **High Performance** and set the fan to **Sport**. Mario Kart needs the fan at full speed instead ([see below](#mario-kart-8-deluxe)).
2. In **Files → Downloads**, extract **RP4-Pro-BotW-Metroid-MarioKart-np168b-r3.zip** once. Leave the two smaller **Mesa-PanVK** ZIPs inside it zipped.
3. Tap **eden-rp4-np168b.apk** and choose **Install** (or **Update**). If Android asks, allow Files to install this app. You can turn that permission off afterward.
4. Open **Eden RP4**. It has its own saves and settings. You can keep regular Eden installed.
5. On a fresh install, follow Eden RP4's setup prompts. Select your `prod.keys`, firmware ZIP and the folder containing your games. Wait for the game covers to appear.

## 2. Add Breath of the Wild's update

1. Open **Settings → Manage Eden data → Install game content**. Pick your **1.9.0 update** file. Wait for the success message.
2. Return to the library. Press and hold the Breath of the Wild cover, tap **Add-ons** and make sure **Update** is checked. Leave other mods off for this test.

Metroid Prime Remastered and Mario Kart 8 Deluxe need nothing here.

## 3. Copy the graphics drivers (once)

Eden can hide the driver menu on this handheld. Use its folder shortcut instead.

1. From Eden RP4's main **Settings**, tap **Open Eden folder**. Android's file manager calls this folder **Eden**. If you have two Eden apps, create an empty folder named `RP4-HERE` beside `config` so you can identify this one later.
2. Open the **☰** side menu, go to **Downloads** and open the extracted setup folder.
3. Press and hold **Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99e.zip**, then tap **Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99g-mk8.zip** to select it too. Tap **⋮ → Copy to**.
4. Open **☰ → Eden**. If there are two, choose the one containing `RP4-HERE`. Find or create the **gpu_drivers** folder alongside `config`. Open **gpu_drivers** and tap **Copy**.

Check that the filenames end in **-distinct-ta-p99e.zip** (Breath of the Wild and Metroid) and **-distinct-ta-p99g-mk8.zip** (Mario Kart). The profiles look for those exact names, so remove any extra `(1)` and space added by the file manager. Older driver ZIPs in the folder can stay.

## 4. Import each game's settings

Do this once for each game. The profile names are the games' title IDs: **01007EF00011E000.ini** is Breath of the Wild, **010012101468C000.ini** is Metroid Prime Remastered and **0100152000022000.ini** is Mario Kart 8 Deluxe.

1. In Eden RP4, press and hold the game cover. Tap **Settings**, then press Back. Return to the library and hold the cover again. This makes the import button appear on a fresh install.
2. If you already customized this game, tap the **up arrow** (Export Config) first to save a backup outside the setup folder. Importing replaces this game's settings.
3. On the **Settings** card, tap the **down arrow** (Import Config). Choose the game's INI from the extracted setup folder. Look for **Imported successfully**.
4. To see FPS, go to the app's main **Settings → Advanced settings → Performance Overlay**. Turn on **Enable Performance Stats Overlay** and **Show FPS**.
5. Close Eden RP4 completely and reopen it. Tap the game cover. If **Launch config** appears, choose **Custom**.

Each profile selects its driver, 1× handheld resolution and 100% speed. Leave the speed limit at 100%.

## Breath of the Wild

1. Look for **Ver. 1.9.0** in the bottom right of the [title screen](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/shots/botw-go-01.png). A new game may go straight into the opening scene. In that case, check the title screen after saving and returning to the menu.
2. During gameplay, open Eden's side menu with Android's Back gesture. Look for **NCE** and **PanVK** at the top. Close the menu to resume.
3. In Kakariko Village, stand near Impa's gate and face down the road toward the shops. Match the camera angle in **Kakariko.png** in the setup folder. Walk left and right for 20 seconds.

Over a one-hour playthrough in and around Kakariko, from a cold start to the handheld's full heat, we measured **29.65 FPS** with 90% and 95% of frames at 33.3 ms (30 FPS). A pre-heated 15-minute run on the road held 29.69 FPS. The live counter will fluctuate.

## Metroid Prime Remastered

1. During gameplay, open Eden's side menu with Android's Back gesture and look for **NCE** and **PanVK** at the top. Close the menu to resume.
2. On the Frigate Orpheon, the Reactor Core Entrance is the Morph Ball room beside the save station before the Parasite Queen ([Frigate.png](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/shots/mpr-frigate-rce.png) in the setup folder). Roll around for 20 seconds, then look around in first person.

Over one hour in the Reactor Core Entrance, alternating four-minute blocks in the Morph Ball and in first person while the room's turrets fired, we measured **59.92 FPS**, with 90%, 95% and 99% of frames at 16.7 ms or less (60 FPS) and 99.83% of frames on time. The handheld was already warm when that hour started. The whole Frigate, from the landing pad to that save station, averaged 59.87 FPS. The live counter will fluctuate.

The first visit to a room can stutter while Eden builds its shaders.

In about seven hours of Metroid testing on this build, Eden closed once with a crash on its graphics thread, in a quiet minute at a save station ([details](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/RESULTS.md#metroid-prime-remastered-deep-frigate-hot-runs-and-a-one-hour-soak-on-np168b-and-p99e-2026-12-20)). Breath of the Wild did not crash on this build. Save at each save station.

## Mario Kart 8 Deluxe

1. Before you play, swipe down twice and tap the **Fan** tile. Choose **Customize** and drag the slider all the way to **max** ([Fan.png](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/shots/rp4-fan-customize-max.png) in the setup folder). The fan is louder than on Sport. You can set it back to Sport for the other games.
2. During a race, open Eden's side menu with Android's Back gesture and look for **PanVK** at the top. Mario Kart 1.0.0 is a 32-bit game, so it runs on Eden's JIT instead of NCE; that is expected. Close the menu to resume.
3. Start a 150cc Grand Prix. Bowser's Castle in the Special Cup ([MarioKart.png](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/shots/mk8d-bowsers-castle.png) in the setup folder) and Grumble Volcano in the Lightning Cup are the heaviest tracks we found.

With the fan at full speed, one hour of 150cc Grand Prix (the Special, Lightning, Triforce and Bell Cups) from a warm start averaged **58.58 FPS**, with 90% and 95% of frames at 16.7 ms or less (60 FPS). 90% of frames held 16.7 ms in every minute of the hour, and on every track, Grumble Volcano included (55.8 FPS on average). A second hour measured 58.66 FPS. With the fan on Sport, the same setup averaged about 56.9 FPS and slipped to 30 FPS for about one frame in ten on its heaviest tracks once the handheld was hot ([all five hours](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/RESULTS.md#the-confirmation-fan-at-100-on-the-planned-route-60-of-60-minutes)). The live counter will fluctuate.

The first visit to a track can stutter while Eden builds its shaders.

We verified the APK and driver libraries against the benchmark builds. The included profiles carry over settings that were global on our device. We haven't tested the full installation on a fresh handheld.

## If something looks wrong

- **Breath of the Wild shows version 1.0.0, JIT or around 20 FPS** — Recheck the update in step 2. The original game ran at about 20 FPS even with tuning. Check the version inside the game.
- **No PanVK label** — Check that the unopened driver ZIPs are directly inside **Eden → gpu_drivers** in the RP4 app's folder. Then repeat step 4. The profiles and drivers work together.
- **The INI is greyed out** — In Android's file manager, use **Copy to → Eden → config → custom** for the INI. If that name already exists, rename the old file to end in `.ini.bak` first. Keep the new filename exactly as shipped. Restart Eden RP4.
- **Need to undo the settings?** Import your backup using step 4. If you had no prior profile, close Eden RP4 and rename the INI in **config → custom** to end in `.bak`. Your saves stay in place.

[Breath of the Wild results](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/RESULTS.md#botw-thermal-steady-state-p90-30-fps-on-np168b-and-p99e-2026-12-19) · [Metroid Prime Remastered results](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/RESULTS.md#metroid-prime-remastered-deep-frigate-hot-runs-and-a-one-hour-soak-on-np168b-and-p99e-2026-12-20) · [Mario Kart 8 Deluxe results](https://github.com/gazhenko/rp4pro-switch-tuning/blob/rp4-np168b-r3/RESULTS.md#the-confirmation-fan-at-100-on-the-planned-route-60-of-60-minutes) · [Gameplay clips](https://github.com/gazhenko/rp4pro-switch-tuning/tree/rp4-np168b-r3/demos)

## Source and verification

[Eden RP4 np168b source and build instructions](https://github.com/gazhenko/rp4pro-switch-tuning/releases/download/rp4-np168b-r3/Eden-RP4-np168b-source.tar.gz) · [PanVK driver patches](https://github.com/gazhenko/rp4pro-switch-tuning/tree/rp4-np168b-r3/panvk)

SHA-256 checksums:

```text
eafa0240899afc9168dcd1f95cd6e133d8183af3cdbfd5e11178bc451159af9e  RP4-Pro-BotW-Metroid-MarioKart-np168b-r3.zip
6dc63ae83e86841a0ffc1f414cfd7fad15889e9d100a63448b6b35d46a7f5122  Eden-RP4-np168b-source.tar.gz
865f1de5936200cec8df3547d6af7541cac5908859b1608c1e78be80ebefbbe6  eden-rp4-np168b.apk (inside the ZIP)
31350d3fcd9bf0f4b0c6db5bec0676a56f18cd152523b50b06abae470f296616  Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99e.zip (inside the ZIP)
71e3aea2bc796f6fa4d997238ede30bb01de4f536a20bcf1e4f45dbc84745d10  Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct-ta-p99g-mk8.zip (inside the ZIP)
```
