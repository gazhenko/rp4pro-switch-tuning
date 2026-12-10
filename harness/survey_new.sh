#!/bin/bash
# survey_new.sh <tag> [key ...]: first pass over the titles added on 2026-12-08 (internal storage Games/switch).
# Per title: take the device lock, launch, PRESSES x (A, wait), screenshot, 20 s bench with movement and A presses,
# screenshot. The screenshots show where the generic input sequence ended up (title screen, intro, gameplay).
H=$(cd "$(dirname "$0")" && pwd); TAG=$1; shift
declare -A FILE=(
  [ff1]="FINAL FANTASY I[01000EA014150000][1.0.0][0][15.0.1].nsp"
  [ff2]="FINAL FANTASY II[01006B7014156000][1.0.0][0][15.0.1].nsp"
  [ff3]="FINAL FANTASY III[01002E2014158000][1.0.0][0][15.0.1].nsp"
  [ff5]="FINAL FANTASY V[0100AA201415C000][1.0.0][0][15.0.0].nsp"
  [ff7]="FINAL FANTASY VII [0100A5B00BDC6000][v0].nsp"
  [ff8]="FINAL FANTASY VIII Remastered [01008B900DC0A000][v0].nsp"
  [catq]="Cat Quest [0100A2F006FBE000][v0] (nsw2u.com).nsp"
  [blanc]="Blanc [010039501405E000][USA][v0].nsp"
  [hades]="Hades [0100535012974000] [v0].nsp"
  [kirby]="Kirby and the Forgotten Land [01004D300C5AE000][v0](eShop).nsp"
  [pmok]="Paper Mario The Origami King [0100A3900C3E2000] [v0].nsp"
  [lgp]="Pokémon Let's Go, Pikachu! [010003F003A34000][v0].nsp"
  [octo]="Octopath Traveler [010057D006492000][v0].nsp"
  [acnh]="Animal Crossing New Horizons [01006F8002326000][v0](eShop).nsp"
  [smo]="Super Mario Odyssey [0100000000010000].xci"
  [botw]="The Legend of Zelda Breath of the Wild [01007EF00011E000][v0].nsp"
  [mpr]="Metroid Prime Remastered [010012101468C000][v0].nsp"
)
for k in ${@:-ff1 ff2 ff3 ff5 ff7 ff8 catq blanc hades kirby pmok lgp octo}; do
  bash $H/devlock.sh take survey-$k; adb logcat -c
  bash $H/title.sh sv-$TAG-$k "${FILE[$k]}" ${BOOT_S:-60} >/dev/null
  for i in $(seq 1 ${PRESSES:-6}); do bash $H/pad.sh a 0.2; sleep 7
    # software keyboard (name entry etc.): type a name and confirm
    if adb shell dumpsys input_method | grep -q 'mInputShown=true'; then
      adb shell input text Rp4; adb shell input tap 1255 178; sleep 3; fi
  done
  bash $H/shot.sh sv-$TAG-$k-pre >/dev/null
  (for i in 1 2 3; do bash $H/pad.sh stick 32000 0 2; bash $H/pad.sh a 0.2; bash $H/pad.sh stick -32000 0 2; bash $H/pad.sh stick 0 32000 1; done) >/dev/null 2>&1 &
  # guard: if the title crashed, the A presses can start another game from Eden's list
  want=$(echo "${FILE[$k]}" | grep -oiE '0100[0-9a-f]{12}' | head -1 | tr a-f A-F)
  got=$(adb logcat -d | grep -oE 'core.cpp:[0-9]+:Load: Loading .*\(0100[0-9A-F]{12}\)' | tail -1 | grep -oE '0100[0-9A-F]{12}')
  [ "$want" = "$got" ] || echo "$k: WRONG TITLE running ($got, wanted $want; crashed?)"
  echo "$k: $(python3 -I $H/bench.py sv-$TAG-$k 20 2>&1 | grep -oE '"(fps_avg|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' ')"
  wait; bash $H/shot.sh sv-$TAG-$k-end >/dev/null
  adb shell am force-stop dev.eden.eden_emulator
  bash $H/devlock.sh release
done
