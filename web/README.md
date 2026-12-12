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
- [demos/README.md](../demos/README.md) supplies the capture metadata. Add each MP4 to that table and put its matching JPG in [demos/thumbs](../demos/thumbs/). The development log links to project commits in local Git history.

## GitHub Pages

The [Pages workflow](../.github/workflows/site.yml) builds this directory on pushes to main, on manual dispatch and daily at 10:17 UTC. The deploy job only runs on main. It uploads `web/dist` directly to Pages. The earlier website source remains in the separate `site` directory.

The [custom domain](public/CNAME) is `rp4p.gazhenko.dev`. GitHub Pages uses the GitHub Actions publishing source and the DNS CNAME points to `gazhenko.github.io`.
