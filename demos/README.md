# Shareable 720p Gameplay Demos (RP4 Pro)

Short (11–36 s), shareable **< 10 MB** 60 fps H.264 MP4 captures of gameplay and labeled story scenes (`1334×750`, `+faststart`, live Eden FPS + Retroid Pocket 4 Pro SoC overlay visible) for every title passing our 720p target bar in [STATUS.md](../STATUS.md).

Pack new captures with [`harness/pack_demo.sh`](../harness/pack_demo.sh) (`bash harness/pack_demo.sh results/rec/<raw>.mp4 <slug>`).

## Recorded Demos (36 / 36 passing titles)

| Title | Video | Size | App / Driver | Recorded FPS (`bench.py`) | Target FPS (unrecorded) | Scene |
|---|---|---:|---|---:|---:|---|
| **Super Mario 3D World** | [sm3dw.mp4](sm3dw.mp4) | 8.6 MB | Official Eden + PanVK `5m` | **59.93** *(p99 16.70 ms, 1% low 59.88)* | 59.96 | World 1-1 gameplay |
| **Bowser's Fury** | [bowsers-fury.mp4](bowsers-fury.mp4) | 8.6 MB | Official Eden + PanVK `5m` + 60 fps handheld patch | **58.06*** *(p50 16.68 ms, p90 16.69 ms)* | 59.96 | Lake Lapcat running & jumping |
| **Super Mario Bros. Wonder** | [smb-wonder.mp4](smb-wonder.mp4) | 8.6 MB | `Eden RP4` (`noquery`+`nopost`+`noevent`) + PanVK `5m` | **59.25*** *(p50 16.68 ms, p90 16.69 ms)* | 59.92 | Flower Kingdom opening stage |
| **Hades** | [hades.mp4](hades.mp4) | 8.6 MB | `Eden RP4` (`lazy_wfi`+`lazy_clear`) + PanVK `5m` | **59.76** *(p99 16.70 ms, 1% low 59.87)* | 60.02 | First Tartarus chamber (running & casting) |
| **Super Mario Odyssey** | [super-mario-odyssey.mp4](super-mario-odyssey.mp4) | 8.6 MB | Official Eden + PanVK `5m` | **59.73** *(p99 16.71 ms, 1% low 59.83)* | 59.91 | Cap Kingdom arrival (opening; heavier kingdoms TBD) |
| **Pokémon Brilliant Diamond** | [pokemon-brilliant-diamond.mp4](pokemon-brilliant-diamond.mp4) | 8.5 MB | `Eden RP4` (`np7`) + PanVK `5m` | **56.00*** *(p50 16.68 ms, p90 16.69 ms)* | 59.68 | Twinleaf Town outdoors (200% limit, 1× speed) |
| **Kirby and the Forgotten Land** | [kirby-forgotten-land.mp4](kirby-forgotten-land.mp4) | 8.8 MB | `Eden RP4` (`noevent` per-game ini) + PanVK `5m` | **30.00** *(30 fps game; p50 33.36 ms)* | 30.0 | Point of Arrival beach (first island) |
| **The Legend of Zelda: Tears of the Kingdom** | [totk.mp4](totk.mp4) | 8.6 MB | `Eden RP4` (per-game `ubo_stream`+`noevent`+`cubo_stream` + render-pass switches) + PanVK | **30.00** *(30 fps game; p50 33.32 ms)* | 29.8 | Opening cave (walking & climbing the wall). Recorded 2026-12-14 |
| **Untitled Goose Game** | [untitled-goose-game.mp4](untitled-goose-game.mp4) | 8.6 MB | Official Eden + stock driver + `stockpin` | **58.82*** *(p50 16.66 ms, p90 16.67 ms)* | 59.96 | Garden start (walking the goose). Recorded 2026-12-14 |
| **The Legend of Zelda: Link's Awakening** | [links-awakening.mp4](links-awakening.mp4) | 8.6 MB | `Eden RP4` np162 + PanVK `6g-afbc-sc10-h16` | **59.43** *(p99 16.72 ms, 1% low 59.79)* | 59.54 | Mabe Village walk along the hedge. Recorded 2026-12-15 |
| **The Legend of Zelda: Breath of the Wild** | [botw.mp4](botw.mp4) | 8.6 MB | `Eden RP4` np162 (`rp4_dl_cached` + render-pass switches) + PanVK `6g-afbc-h16-distinct` | **29.76** *(30 fps game; p50 33.32 ms, p90 33.34 ms)* | 29.9 | Kakariko Village (Impa's house, campfire, shops, and Goddess Statue pond). Recorded 2026-12-15 |
| **Metroid Prime Remastered** | [metroid-prime-remastered.mp4](metroid-prime-remastered.mp4) | 8.8 MB | Official Eden + PanVK `5m` | **59.07*** *(p50 16.68 ms, p90 16.69 ms)* | 59.97 | Frigate Orpheon entrance in first person. The separate Morph Ball benchmark used Eden RP4 np162 with PanVK `distinct-ta` |
| **LEGO Horizon Adventures** | [lego-horizon.mp4](lego-horizon.mp4) | 8.2 MB | Eden RP4 np162 + PanVK `6g-afbc-h16-distinct` | **30.63** *(p50 33.32 ms, p99 49.99 ms)* | 30.76 | Aloy explores the snowy prologue village. Recorded 2026-12-15 |
| **FINAL FANTASY I** | [ff1.mp4](ff1.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m | **60.02** *(p50 16.66 ms, p99 16.67 ms)* | 59.96 | Exploring Castle Cornelia. Recorded 2026-12-15 |
| **FINAL FANTASY VI** | [ff6.mp4](ff6.mp4) | 8.0 MB | Eden RP4 np162 + PanVK 5m | **59.11** *(p50 16.66 ms, p99 16.67 ms)* | 59.96 | Magitek march and battle in Narshe. Recorded 2026-12-15 |
| **FINAL FANTASY III** | [ff3.mp4](ff3.mp4) | 5.6 MB | Eden RP4 np162 + PanVK 5m | **60.02** *(p50 16.66 ms, p99 16.67 ms)* | 59.96 | Altar Cave exploration (16-second excerpt from a 33-second measurement). Recorded 2026-12-15 |
| **FINAL FANTASY II** | [ff2.mp4](ff2.mp4) | 6.8 MB | Eden RP4 np162 + PanVK 5m | **59.93** *(p50 16.66 ms, p99 16.67 ms)* | 59.11 | Opening story sequence in Fynn (cutscene). Recorded 2026-12-15 |
| **FINAL FANTASY IV** | [ff4.mp4](ff4.mp4) | 7.9 MB | Eden RP4 np162 + PanVK 5m | **59.90** *(p50 16.66 ms, p99 16.67 ms)* | 59.83 | Red Wings airship flight and the opening flashback (cutscene). Recorded 2026-12-15 |
| **FINAL FANTASY V** | [ff5.mp4](ff5.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m | **59.93** *(p50 16.66 ms, p99 16.67 ms)* | 59.96 | Opening flight over Castle Tycoon (cutscene). Recorded 2026-12-15 |
| **Cat Quest** | [cat-quest.mp4](cat-quest.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m | **60.02** *(p50 16.66 ms, p99 16.67 ms)* | 59.96 | Running along the coast near Mewtown in the movement tutorial. Recorded 2026-12-15 |
| **ANIMAL WELL** | [animal-well.mp4](animal-well.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m | **59.78** *(p50 16.66 ms, p99 16.70 ms)* | 59.96 | Running and jumping in the first room. Recorded 2026-12-15 |
| **Celeste** | [celeste.mp4](celeste.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m | **60.02** *(p50 16.66 ms, p99 16.67 ms)* | 59.99 | Jumping across the snowy platforms in the prologue. Recorded 2026-12-15 |
| **Tinykin** | [tinykin.mp4](tinykin.mp4) | 8.2 MB | Eden RP4 np162 + stockpin 2 (200% limit) | **59.99** *(p50 16.66 ms, p99 16.68 ms)* | 59.80 | Exploring the room around the desk and record. Recorded 2026-12-15 |
| **The Alto Collection** | [alto-collection.mp4](alto-collection.mp4) | 8.0 MB | Eden RP4 np162 + PanVK 5m | **60.02** *(p50 16.66 ms, p99 16.67 ms)* | 59.96 | Alto’s Adventure downhill tutorial and jumps. Recorded 2026-12-15 |
| **Stardew Valley** | [stardew-valley.mp4](stardew-valley.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m | **59.75** *(p50 16.66 ms, p99 16.67 ms)* | 59.99 | Walking from the farm to the spring bus stop and back. Recorded 2026-12-15 |
| **Little Kitty, Big City** | [little-kitty-big-city.mp4](little-kitty-big-city.mp4) | 7.8 MB | Official Eden + PanVK 5m | **29.99** *(p50 33.32 ms, p99 50.00 ms)* | 29.93 | Opening fall (cutscene). The next shot stalled on the trash can in repeat tests, so gameplay still needs verification. Recorded 2026-12-15 |
| **BLANC** | [blanc.mp4](blanc.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m | **56.11** *(p50 16.66 ms, p99 33.33 ms)* | 51.6 | Snowstorm and wolf cub (cutscene). Recorded 2026-12-15 |
| **Hollow Knight: Silksong** | [silksong.mp4](silksong.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m | **59.81** *(p50 16.66 ms, p99 16.68 ms)* | 59.54 | Running and jumping in Moss Grotto. Recorded 2026-12-15 |
| **Octopath Traveler** | [octopath-traveler.mp4](octopath-traveler.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m | **29.96** *(p50 33.32 ms, p99 50.00 ms)* | 29.98 | Exploring the traveler selection map (menu). Recorded 2026-12-15 |
| **FINAL FANTASY VII** | [ff7.mp4](ff7.mp4) | 1.5 MB | Eden RP4 np162 + PanVK 5m | **29.59** *(p50 33.32 ms, p99 49.99 ms)* | 30 | Midgar train arrival (intro). 13-second excerpt from a 33-second measurement. Recorded 2026-12-15 |
| **Sea of Stars** | [sea-of-stars.mp4](sea-of-stars.mp4) | 6.3 MB | Eden RP4 np162 + PanVK 5m | **59.93** *(p50 16.66 ms, p99 16.68 ms)* | 59.8 | Finishing the Mountain Trail encounter (11-second excerpt from a 33-second measurement). Recorded 2026-12-15 |
| **Animal Crossing: New Horizons** | [acnh.mp4](acnh.mp4) | 2.4 MB | Eden RP4 np162 + PanVK 5m | **30.01** *(p50 33.32 ms, p99 50.00 ms)* | 29.96 | Timmy and Tommy welcome the player at Nook Inc. (intro). 18-second excerpt from a 33-second measurement. Recorded 2026-12-15 |
| **Paper Mario: The Origami King** | [paper-mario-origami-king.mp4](paper-mario-origami-king.mp4) | 8.2 MB | Eden RP4 np162 + stockpin 4 | **30.02** *(p50 33.32 ms, p99 66.64 ms)* | 29.96 | Walking and jumping with Luigi outside Peach’s Castle. Recorded 2026-12-15 |
| **FINAL FANTASY VIII Remastered** | [ff8.mp4](ff8.mp4) | 7.4 MB | Eden RP4 np162 + PanVK 5m | **30.75** *(p50 33.32 ms, p99 49.99 ms)* | 30.79 | Infirmary dialogue after naming Squall (intro). Recorded 2026-12-15 |
| **Pokémon: Let's Go, Pikachu!** | [pokemon-lets-go-pikachu.mp4](pokemon-lets-go-pikachu.mp4) | 8.2 MB | Eden RP4 np162 + PanVK 5m with a single right Joy-Con | **29.99** *(p50 33.32 ms, p99 50.00 ms)* | 29.98 | Walking around the bedroom in Pallet Town. Recorded 2026-12-15 |
| **Mario Kart 8 Deluxe** | [mk8d.mp4](mk8d.mp4) | 8.3 MB | Eden RP4 np162 + PanVK 5m | **59.96** *(p50 16.66 ms, p99 16.68 ms)* | 59.77 | Grand Prix lap one at Mario Kart Stadium with Smart Steering. Recorded 2026-12-15 |

\* Recording on the device can lower performance by 1–4 fps in GPU-heavy scenes. The 24 clips added in the December 15 gallery update use a 33-second measurement within a 35-second capture. Shorter excerpts retain the rate for the measured window. Each clip describes its scene and setup. The separate [benchmarks](../STATUS.md) can use different scenes or driver builds.

The [gallery](https://rp4p.gazhenko.dev/#demos) covers all 36 games. Its **Story & menus** filter groups cutscenes, introductions and the Octopath Traveler selection map. Those clips are candidates for future gameplay recordings. Little Kitty, Big City also needs a fresh check after the opening fall.
