# Switch Tuning website

The hero pairs four original pixel landscapes with a [3D Retroid Pocket 4 Pro](public/retroid-pocket-4-pro.glb). Its LCD plays the project's recordings muted in sequence. Drag the handheld to inspect it from any angle. Tap the screen or Start to pause and resume. Select skips to the next game. The D-pad and face buttons change both the game and the world. The separate world arrows change only the landscape.

The title below the handheld and **Watch demo** open the current recording in a larger player. The in-model recording pauses while that player is open, when the device leaves the viewport or when the tab is hidden. Reduced motion and browser autoplay restrictions leave playback under manual control. Without WebGL, the site projects the video onto a rendered still of the handheld.

## Model and references

The 16Bit finish and control placement follow the [DROIX product gallery](https://droix.net/product/retroid-pocket-4-pro/) and [Pocket 4 Pro review photos](https://droix.net/blogs/retroid-pocket-4-pro-review-with-video/). [Retro Catalog](https://retrocatalog.com/retro-handhelds/retroid-pocket-4-pro) lists the nominal dimensions as 184.8 × 82.6 × 15.8 mm. The model is a visual reconstruction. Individual curves and control dimensions are estimates from those views.

[The generator](scripts/model.mjs) builds the mesh in centimetres and exports a standalone GLB in metres. The named Display mesh accepts a video texture at runtime. No product photos are served by the site. The generated model and its WebP fallback are included, so the daily build needs neither a browser nor a graphics driver.

To change the geometry, run `npm run model` from this directory. With the development server running on port 4174, run `CHROMIUM=/usr/bin/chromium npm run poster` to regenerate the still. If you change the resting angle or lens, update the fallback projection in [world.js](src/world.js) too.

## Local comparison

Use Node 24 or newer. From this directory, run the following commands.

```sh
npm ci
npm run dev -- --host 127.0.0.1 --port 4174 --strictPort
```

Open <http://127.0.0.1:4174>. The server watches the source tables and refreshes the local project data at 10:17 UTC daily while running. It reads this checkout without fetching from GitHub. The update date follows project activity, so a rebuild alone does not make an old result look new.

To verify the production build, use the following commands.

```sh
npm test
npm run build
CHROMIUM=/usr/bin/chromium npm run test:browser
npm run preview
```

The browser test uses Playwright. Set `CHROMIUM` to the installed Chromium executable with H.264 support, or omit it to use Playwright's installed browser. The build writes `dist/`. The bundle includes local fonts, artwork, thumbnails and all recorded demos. The handheld loads one recording at a time.

## Where updates come from

- [STATUS.md](../STATUS.md) supplies the title list, verdicts, measurement details and current development headline. [README.md](../README.md) supplies summary rates, tuning notes and target groups. Multi-scene games show the demanding scene. Mario Kart uses the Grand Prix range from the status row while it lists both replay and race rates.
- [scripts/project.js](scripts/project.js) selects representative runs from [results](../results/) for charts. Each bar retains the slowest frame in a short interval. A sample run can differ from a rounded or multi-run headline. Add a verified label to `samples` for new charts. A title without a selected run still appears in the table.
- Each game's **stage** comes from evidence in the repository, in order: *Not tested*, *In progress*, *Passes short runs*, *Passes 1-hour soak* and *Guide published*. A game passes short runs when the p90 frame of its sample run is within its frame budget (16.7 ms at 60 fps, 33.3 ms at 30, plus 1% for presentation jitter). It passes the soak when the newest `results/soak-<slug>-1h-*-<YYYYMMDD>.json` for the game (the `soaks` map in [scripts/project.js](scripts/project.js)) has p90 within budget over at least 58 minutes. [docs/guides.md](../docs/guides.md) lists published guides. Each stage needs the earlier ones, so a guide without a passing soak still shows the earlier stage. Native-rate titles without a sample keep the pass recorded in STATUS.md.
- [demos/README.md](../demos/README.md) supplies the capture metadata. Add each MP4 to that table and put its matching JPG in [demos/thumbs](../demos/thumbs/). The development log links to project commits in local Git history.

## Maintaining the tuning tracker

The [Tuning view](https://rp4p.gazhenko.dev/#optimizations) reads [OPTIMIZATIONS.md](../OPTIMIZATIONS.md).
When a code change could affect other games, add or update its row alongside the results. Record the build, the affected code path, any tradeoffs and a link to a heading in [RESULTS.md](../RESULTS.md) or to the relevant build notes. Mark the scope as **Default**, **Opt-in**, **Variant** or **Trial**. Put each RP4 setting name in backticks in the fourth column. Use the exact game names in [STATUS.md](../STATUS.md) separated by ` · `. List a game only when there is a recorded check. Keep negative results and unchanged controls.

The [library settings](../configs/OPTIMIZATION_PROFILES.md) are a dated snapshot. The game filter combines recorded checks with enabled overrides and labels where the setting alone connects a game to a change. A saved setting provides no evidence about a speedup. A checked game can also have the setting turned off after a regression.

**Compare checks** shows the saved driver and check counts for every game, including games with no individual changes checked. Each component counts one check per change and game, even for comparisons with multiple runs. The bars use the same scale for both components. Selecting a title clears the filters and opens its profile. **Only changes checked in multiple games** keeps rows with at least two titles in the Games checked column, including regressions and trials.

The optional **Include shared defaults without a game check** filter adds default emulator changes and, for a saved PanVK profile, default PanVK changes. Mark an emulator default restricted to PanVK by starting the fourth column with “PanVK only.” All driver defaults in this log are PanVK changes. Driver variants and trials require a recorded check to appear for a game. The extra rows appear last with the label **Shared only**. They do not affect the count of checked titles.

Open a default change to see the same relationship from the other direction. **More profiles to check** groups possible matches by saved driver and excludes titles with recorded checks. A driver family alone cannot confirm that a build includes a change or a game exercises it.

After changing a driver or a saved setting, regenerate the snapshot from a verified, complete offline copy of Eden's `config` directory, including `config.ini` and `custom/`. Missing per-game files inherit the global driver. Keep the input outside the repository. From `web/`, substitute the actual backup location, build and date.

```sh
node scripts/profile-snapshot.js /path/to/verified/config np138 2026-12-13
npm test
npm run build
```

Review the snapshot diff before committing. The export includes title names, known driver labels, active per-game RP4 switches and two built-in Eden settings.

- `frame_pacing_mode=1` selects Target_30 and runs the Android presentation change.
- `fast_gpu_time` changes the GPU timer the guest reads. The global value is Normal (0). A game using a local value can select Medium (1) or High (2). In np138, a local `\default=true` resets this setting to Medium, regardless of the stored number. Check the compiled default in Eden's `src/common/settings.h` if it changes in a future build.

Other pacing modes and inherited settings stay out of the per-game list. The tests check title coverage, evidence links, saved switches and consistency with the checked-in RP4 configs. Run the browser check above after changes to the controls.

## GitHub Pages

The [Pages workflow](../.github/workflows/site.yml) builds this directory on pushes to main and on manual dispatch. At 10:17 UTC the daily run checks the last successful main run. It retries the build and deployment if the commit differs or the check fails. Use manual dispatch to force a fresh build of the same commit. The deploy job only runs on main. It uploads `web/dist` directly to Pages. The earlier website source remains in the separate `site` directory.

The [custom domain](public/CNAME) is `rp4p.gazhenko.dev`. GitHub Pages uses the GitHub Actions publishing source and the DNS CNAME points to `gazhenko.github.io`.
