# Breath of the Wild on the Retroid Pocket 4 Pro

**[Download BOTW-RP4-Pro-np162.zip (35 MB)](https://github.com/gazhenko/rp4pro-switch-tuning/releases/download/botw-np162/BOTW-RP4-Pro-np162.zip)** on your Retroid Pocket 4 Pro. This is the only download you need from this release.

We measured **about 30 FPS at 1× handheld (720p)** in three areas. You can set this up on the handheld without a computer, root access or command-line tools.

## Before you start

The ZIP includes Eden RP4 np162, the PanVK Distinct driver, a game profile, an offline guide and a reference screenshot. This is a community build signed with a shared Android debug key. Get the APK and any updates directly from this project's releases.

> **Newer builds.** This download is unchanged, and its profile still loads the Distinct driver. Our newest tested setup is Eden RP4 np168b with PanVK `6g-afbc-h16-distinct-ta-p99e`, which kept 95% of frames at or under 33.34 ms (30 fps) through 15 minutes of hot play ([results](../RESULTS.md#botw-thermal-steady-state-p90-30-fps-on-np168b-and-p99e-2026-12-19)). It isn't packaged for download yet. The [standalone game profile](../configs/botw-standalone/01007EF00011E000.ini) in this repository already names that driver, so use the profile from the ZIP with this guide.

Bring your own Switch copy of Breath of the Wild, its **1.9.0 update**, your `prod.keys` file and your Switch firmware ZIP. The setup ZIP contains no games, updates, keys, firmware or saves.

## 1. Install Eden RP4

1. Swipe down twice on the Retroid. Select **High Performance** and set the fan to **Sport**.
2. In **Files → Downloads**, extract **BOTW-RP4-Pro-np162.zip** once. Leave the smaller **Mesa-PanVK** ZIP inside it zipped.
3. Tap **eden-rp4-np162.apk** and choose **Install**. If Android asks, allow Files to install this app. You can turn that permission off afterward.
4. Open **Eden RP4**. It has its own saves and settings. You can keep regular Eden installed.

## 2. Add the game and its update

1. Follow Eden RP4’s setup prompts. Select your `prod.keys`, firmware ZIP and the folder containing the base game. Wait for the game cover to appear.
2. Open **Settings → Manage Eden data → Install game content**. Pick your **1.9.0 update** file. Wait for the success message.
3. Return to the library. Press and hold the game cover, tap **Add-ons** and make sure **Update** is checked. Leave other mods off for this test.

## 3. Copy the graphics driver

Eden can hide the driver menu on this handheld. Use its folder shortcut instead.

1. From Eden RP4’s main **Settings**, tap **Open Eden folder**. Android’s file manager calls this folder **Eden**. If you have two Eden apps, create an empty folder named `RP4-HERE` beside `config` so you can identify this one later.
2. Open the **☰** side menu, go to **Downloads** and open the extracted setup folder.
3. Press and hold **Mesa-PanVK-26.3.1-rp4-g77-6g-afbc-h16-distinct.zip**. Tap **⋮ → Copy to**.
4. Open **☰ → Eden**. If there are two, choose the one containing `RP4-HERE`. Find or create the **gpu_drivers** folder alongside `config`. Open **gpu_drivers** and tap **Copy**.

Check that the filename ends in **-distinct.zip**. The profile looks for that exact name, so remove any extra `(1)` and space added by the file manager.

## 4. Import the game settings

1. In Eden RP4, press and hold the game cover. Tap **Settings**, then press Back. Return to the library and hold the cover again. This makes the import button appear on a fresh install.
2. If you already customized this game, tap the **up arrow** (Export Config) first to save a backup outside the setup folder. Importing replaces this game’s settings.
3. On the **Settings** card, tap the **down arrow** (Import Config). Choose **01007EF00011E000.ini** from the extracted setup folder. Look for **Imported successfully**.
4. To see FPS, go to the app’s main **Settings → Advanced settings → Performance Overlay**. Turn on **Enable Performance Stats Overlay** and **Show FPS**.
5. Close Eden RP4 completely and reopen it. Tap the game cover. If **Launch config** appears, choose **Custom**.

The profile selects the driver, 1× handheld resolution, 100% speed and 30 FPS pacing. Leave the speed limit at 100%.

## 5. Check that it worked

1. Look for **Ver. 1.9.0** in the bottom right of the [title screen](../shots/botw-go-01.png). A new game may go straight into the opening scene. In that case, check the title screen after saving and returning to the menu.
2. During gameplay, open Eden’s side menu with Android’s Back gesture. Look for **NCE** and **PanVK** at the top. Close the menu to resume.
3. Walk through the area once to let shaders build. Then walk left and right for **20 seconds** with the camera steady. Repeat once without recording.

Early in the game, try the Great Plateau forest near the Temple of Time. In Kakariko Village, stand near Impa’s gate and face down the road toward the shops. Match the [camera angle](../shots/botw-np162-shops-krel-c-r1-pre.png) or open **Kakariko.png** in the setup folder.

Our two road walks averaged **29.78 and 29.91 FPS**. The forest and the view facing Impa’s gate averaged **29.98 FPS**. The live counter will fluctuate. These were short walks, and the device ran hot in Kakariko. Allow it to cool if performance drops during play.

We verified the APK and driver library against the benchmark builds. The included profile carries over settings that were global on our device. We haven't tested the full installation on a fresh handheld.

## If something looks wrong

- **Version 1.0.0, JIT or around 20 FPS** — Recheck the update in step 2. The original game ran at about 20 FPS even with tuning. Check the version inside the game.
- **No PanVK label** — Check that the unopened driver ZIP is directly inside **Eden → gpu_drivers** in the RP4 app’s folder. Then repeat step 4. The profile and driver work together.
- **The INI is greyed out** — In Android’s file manager, use **Copy to → Eden → config → custom** for the INI. If that name already exists, rename the old file to `01007EF00011E000.ini.bak` first. Keep the new filename exactly **01007EF00011E000.ini**. Restart Eden RP4.
- **Need to undo the settings?** Import your backup using step 4. If you had no prior profile, close Eden RP4 and rename the INI in **config → custom** to end in `.bak`. Your saves stay in place.

[Watch the gameplay clip](../demos/botw.mp4) · [Read the test results](../RESULTS.md#np162-as-the-release)
