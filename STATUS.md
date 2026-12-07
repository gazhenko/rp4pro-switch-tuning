# Status: every Switch title on the device at 60 fps, 720p

Goal (owner, 2026-12-06): every Switch game on the RP4 Pro (Eden v0.2.1, handheld 1.0x = 720p) at a 60 fps
average. Updated and pushed after each title or driver milestone. Details and raw data are in `RESULTS.md` and
`results/`.

Driver: tuned PanVK `rp4-g77-3q` (`panvk/0003-rp4-g77-perf-cumulative.patch`) unless noted. Metric: `bench.py`
(SurfaceFlinger presented frames), 30 s windows of gameplay after loading.

| Title | Title ID | Keys | Status | fps @ 720p | Notes |
|---|---|---|---|---|---|
| Super Mario 3D World | 010028600EBDA000 | ok | ✅ | 1-1 **60.02** (p99 16.68 ms), World 1 map **59.93** | |
| Bowser's Fury | 010028600EBDA000 | ok | ✅ | **59.86 / 59.76 / 59.70** | Uses the handheld 60 fps patch, `patches/bf-handheld-60fps.pchtxt`. |
| Mario Kart 8 Deluxe | 0100152000022000 | ok | ⛔ blocked | — | The game's own keys are fine. The firmware 18.1 dump needs `master_key_11`; prod.keys stops at `_10` (RESULTS.md). |
| ANIMAL WELL | 010020D01AD24000 | ok (`_10`) | ⏳ to test | | |
| Celeste | 01002B30028F6000 | ok | ✅ | **59.99** (p99 16.68 ms, GPU 17 %) | Forsaken City gameplay. Runs v1.0.0.0, because Eden doesn't apply the update in `updates/`. |
| FINAL FANTASY IV | 01004B301415A000 | ok | ⏳ to test | | |
| FINAL FANTASY VI | 0100AA001415E000 | ok | ⏳ to test | | |
| Little Kitty, Big City | 01000A4019FA2000 | ok (`_10`) | ⏳ to test | | |
| Pokémon Brilliant Diamond | 0100000011D90000 | ok | ⏳ to test | | |
| Sea of Stars | 01008C0016544000 | ok | ⏳ to test | | |
| Stardew Valley | 0100E65002BB8000 | ok | ✅ | farm **59.99** (p99 16.68 ms, GPU 25 %), farmhouse 60.02 | New save, walking on the farm with the D-pad. In character creation, two single frames had missing text labels (not yet checked against the stock driver). |
| Super Mario Bros. Wonder | 010015100B514000 | ok (`_10` with update) | ⏳ to test | | |
| The Alto Collection | 01006B100E44C000 | ok | ⏳ to test | | |
| The Legend of Zelda: Link's Awakening | 01006BB00C6F0000 | ok | ⏳ to test | | |
| Tinykin | 0100A73016576000 | ok | ⏳ to test | | |
| Untitled Goose Game | 010082400BCC6000 | ok | ⏳ to test | | |

Keys column: `harness/nsp_keygen.py` reads the NCA headers of each NSP (and its update) over adb and checks the highest
`master_key_XX` they need against prod.keys. It prints no key material. Every title's own content decrypts with the
installed keys.
Not counted: `Cat Quest` (only a macOS `._` metadata file is on the card, no game).

## Log
- 2026-12-06: Celeste and Stardew Valley pass at 60 on `rp4-g77-3q`. Next: ANIMAL WELL.
- 2026-12-06: `rp4-g77-3q`. Semaphore waits now go to the GPU (PanVK used to block the CPU inside `vkQueueSubmit()` on extra waits); atom allocation is O(n). BF 58.6 → 59.8; SM3DW + BF done.
- 2026-12-06: Library added to the goal. Key check done for all 15 titles. SM3DW and BF are at the numbers above with
  the 3-job-slot JM scheduler (`rp4-g77-3j`).
