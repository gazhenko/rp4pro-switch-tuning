# Library coverage: laptop + Nextcloud → device (checked 2026-12-08)

Every Switch title and update found on the laptop and on the Nextcloud server is on the device.
**Re-checked 2026-12-11:** the laptop has nothing new beyond Super Mario Odyssey (12-09), Silksong and Tears of the Kingdom
(12-10), all on the device. The Nextcloud server still holds the same 3 Switch files, none added since 12-07.
**Re-checked 2026-12-15:** no Switch file on the laptop is newer than 12-11, and the Nextcloud server still holds the
same 3 Switch files. Status and fps for each title are in `STATUS.md`.

Sources scanned:
- Laptop: `find ~ -maxdepth 5` for `*.nsp/*.xci/*.nsz/*.xcz` (`~/Downloads`, `~/Documents/Tor/Final Fantasy Pixel
  Remaster`, `~/Nextcloud/ROMs`).
- Nextcloud server (192.168.1.75): every `*.nsp/*.xci/*.nsz/*.xcz/*.rar/*.zip/*.7z` under the Nextcloud data
  directory (12,954 files, almost all retro ROM zips). Switch content is only in `Shared/ROMs/Switch`,
  `Shared/ROMs/Switch/new` and `Shared/ROMs/Sync-new-4-13-25`.

Device locations: SD card `Games/roms/switch` (original 15 titles) and internal `Games/switch` (added titles).
`updates/` subfolders hold the updates.

| Title | Source | Base on device | Update on device | Status |
|---|---|---|---|---|
| FINAL FANTASY I / II / III | laptop (`Documents/Tor`) | ✅ internal | — | ✅ 59.96 |
| FINAL FANTASY IV / VI | laptop (`Documents/Tor`, updates in `Downloads`) | ✅ SD | ✅ | ✅ 60 |
| FINAL FANTASY V | laptop | ✅ internal | — | ✅ |
| FINAL FANTASY VII / VIII | laptop | ✅ internal | — | ✅ native rate (30) |
| Cat Quest | laptop (`Downloads`) | ✅ internal | ✅ (`.nsz`) | ✅ |
| Celeste | laptop (`Downloads`) | ✅ SD | ✅ | ✅ |
| Super Mario Bros. Wonder | laptop (`Downloads`) | ✅ SD | ✅ | ⚠️ 48 (GPU-bound) |
| Octopath Traveler | Nextcloud `Sync-new-4-13-25` (also synced to laptop) | ✅ internal | ✅ | ✅ native 30 |
| LEGO Horizon Adventures | Nextcloud `Switch/` (also synced to laptop) | ✅ internal | — | ⛔ needs `master_key_11` |
| BLANC | Nextcloud `Switch/` (rar) | ✅ internal | — | ✅ 51.6 (30 fps game) |
| Paper Mario: The Origami King | Nextcloud `Switch/` (rar) | ✅ internal | ✅ | ⚠️ 26 of 30 (stock driver) |
| Kirby and the Forgotten Land | Nextcloud `Switch/` (rar) | ✅ internal | — (none on server) | ⚠️ 29.5 of 30 |
| Animal Crossing: New Horizons | Nextcloud `Switch/new` (rar) | ✅ internal | ✅ | ✅ 30 cap |
| Pokémon Let's Go, Pikachu! | Nextcloud `Switch/new` (rar) | ✅ internal | ✅ | ✅ 30 cap (right Joy-Con) |
| Hades | Nextcloud `Switch/new` (rar) | ✅ internal | ✅ | ⚠️ 57 (GPU-bound) |
| The Legend of Zelda: Link's Awakening | Nextcloud `Switch/new` (rar) | ✅ SD (already there) | ✅ | ⚠️ 50, flashing fixed |
| Untitled Goose Game | Nextcloud `Switch/new` (rar) | ✅ SD (already there) | ✅ | ✅ |
| The Legend of Zelda: Breath of the Wild | owner, `Downloads` (7z, 2026-12-09) | ✅ internal (md5 checked) | ✅ v1.6.0 + DLC 1 | ⚠️ 17 of 30 (GPU serialized) |
| Super Mario Odyssey | owner, `Downloads` (xci, 2026-12-09) | ✅ internal | ✅ v1.4.1 | ✅ 59.9 (opening) |
| Metroid Prime Remastered | owner, `Downloads` (nsp, 2026-12-10, md5 checked on device) | ✅ internal | — (v0) | ✅ 59.3–59.7 (Frigate Orpheon) |

Titles that were already on the SD card before the scan (ANIMAL WELL, Little Kitty Big City, Mario Kart 8 Deluxe,
Pokémon Brilliant Diamond, Sea of Stars, Stardew Valley, SM3DW + Bowser's Fury, The Alto Collection, Tinykin) are
covered in `STATUS.md`. None of the sources had a Switch title that isn't on the device.
