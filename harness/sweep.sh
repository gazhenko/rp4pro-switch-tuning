#!/bin/bash
# sweep.sh <tag> [title-key ...]: quick regression sweep of the passing titles on the current global driver.
# Per title: launch, A presses to get past title/continue screens, 20 s bench with movement input, screenshot.
# It checks fps and rendering after a driver change; it is not the per-title gameplay bench.
H=$(cd "$(dirname "$0")" && pwd); TAG=$1; shift
declare -A FILE=(
  [aw]="ANIMAL WELL [010020D01AD24000][USA][v0].nsp"
  [celeste]="Celeste [01002B30028F6000][v0].nsp"
  [ff4]="FINAL FANTASY IV[01004B301415A000][1.0.0][0][15.0.1].nsp"
  [ff6]="FINAL FANTASY VI[0100AA001415E000][1.0.0][0][15.0.0].nsp"
  [sos]="Sea of Stars [01008C0016544000][USA][v1045861].nsp"
  [stardew]="Stardew Valley [0100e65002bb8000] [v0].nsp"
  [alto]="The Alto Collection [01006B100E44C000] [v0].nsp"
)
declare -A PRESSES=([aw]=4 [celeste]=5 [ff4]=3 [ff6]=3 [sos]=4 [stardew]=3 [alto]=2)
for k in ${@:-aw celeste ff4 ff6 sos stardew alto}; do
  bash $H/title.sh sw-$TAG-$k "${FILE[$k]}" ${BOOT_S:-50} >/dev/null
  for i in $(seq 1 ${PRESSES[$k]}); do bash $H/pad.sh a 0.2; sleep 8; done
  bash $H/shot.sh sw-$TAG-$k-pre >/dev/null
  (for i in 1 2 3; do bash $H/pad.sh stick 32000 0 2; bash $H/pad.sh a 0.2; bash $H/pad.sh stick -32000 0 2; bash $H/pad.sh stick 0 32000 1; done) >/dev/null 2>&1 &
  echo "$k: $(python3 -I $H/bench.py sw-$TAG-$k 20 2>&1 | grep -oE '"(fps_avg|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' ')"
  wait; bash $H/shot.sh sw-$TAG-$k-end >/dev/null
done
