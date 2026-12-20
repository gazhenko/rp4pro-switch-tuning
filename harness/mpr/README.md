# Metroid Prime Remastered Frigate bench

Scripts behind the [2026-12-20 Metroid results](../../RESULTS.md#metroid-prime-remastered-deep-frigate-hot-runs-and-a-one-hour-soak-on-np168b-and-p99e-2026-12-20).
They drive Eden RP4 over adb on the RP4 Pro (`/dev/input/event3`), take the shared device lock
([`devlock.sh`](../devlock.sh)) and never leave a `debug.*` property set.

| Script | Does |
|---|---|
| `mpr_hot.sh LABEL` | Pre-heated bench in the Reactor Core Entrance: load the slot-2 save at the Frigate save station, walk out, roll the Morph Ball until AP reaches `HEAT_AP`, then record 60 s of Morph Ball and 60 s of first person with `bench_hot.py`. `DRIVER_ZIP`, `EXTRA_INI`, `EXTRA_PROPS`, `CHEAT`, `SPOT=save` (stay in the save station), `COOL=1` (cool runs first). |
| `mpr_soak.sh LABEL` | `MINUTES` (60) of continuous play in the same room with `record_soak.py`: `BLOCK`-second blocks (240) alternating Morph Ball rolling and first-person strafing with a charged shot, a marker per block and a screenshot at each block boundary. |
| `load_slot2.sh` | Menu navigation from boot to the slot-2 spawn, driven by `scr.py`, which classifies the screen against the small references in `ref/`. A is never pressed in the slot menu unless slot 2 is highlighted. |
| `spot_rce.sh`, `spot_rcefp.sh` | The Morph Ball circle and the first-person strafe. Their loops stop sending input as soon as Eden's process changes. |
| `mpr_save.sh` | Verifies the owner's `save.bin` (slot 1) before a run, pushes the bench file, and restores and verifies the owner's file afterwards. Both files stay outside the repo. |
| `cheat-infhp.txt` | Infinite energy for build ID `67C9CA1428222752` (v1.0.0), from the public switch-cheats-db. Pushed to `load/010012101468C000/rp4-bench-infhp/cheats/` for the run and removed after. |
| `make_card_mpr.py` + `card_template.html` | The share card for a soak directory. |
| `make_standalone.py` | Turns a promoted per-game profile into the release's standalone profile by baking in the 19 global settings the BotW standalone profile carries. A setting the profile already sets per-game keeps its own value. |
| `segs.py`, `cmp.py` | Per-marker segment stats for a recording; a table of `bench_hot.py` results. |

At 60 Hz a frame under 25 ms is on time (1v). Percentiles are nearest-rank.
