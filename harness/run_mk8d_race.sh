#!/bin/bash
# run_mk8d_race.sh <label>: Mario Kart 8 Deluxe (v1.0.0), title (L+R) -> Mii (2nd) -> Single Player -> Grand Prix
# (defaults through cc / character / kart) -> Mushroom Cup, then drives (A held, light steering) and benches
# N (default 3) windows of SECS (default 30) seconds. The first windows include pipeline builds on a cold cache.
# EDEN_PKG selects the app.
H=$(cd "$(dirname "$0")" && pwd); L=$1; S=${SECS:-30}; N=${N:-3}
LR() { adb shell "sendevent /dev/input/event3 1 310 1; sendevent /dev/input/event3 1 311 1; sendevent /dev/input/event3 0 0 0; sleep 0.3; sendevent /dev/input/event3 1 310 0; sendevent /dev/input/event3 1 311 0; sendevent /dev/input/event3 0 0 0"; }
bash $H/title.sh $L "Mario Kart 8 Deluxe [0100152000022000][v0].nsp" ${BOOT_S:-60} >/dev/null
bash $H/pad.sh a 0.2; sleep 4; LR; sleep 8; bash $H/shot.sh $L-mii >/dev/null
bash $H/pad.sh right; sleep 1; bash $H/pad.sh a 0.2; sleep 6
for i in 1 2 3 4 5 6 7 8 9; do bash $H/pad.sh a 0.2; sleep 4; done
sleep 20; bash $H/shot.sh $L-start >/dev/null
bash $H/ingame.sh || exit 2
# INTRO=1: start the race and screenshot the intro flyover / "1st Race" close-up (artifact checks), no bench.
if [ -n "$INTRO" ]; then bash $H/pad.sh a 0.2; for i in 1 2 3 4 5 6; do sleep 3; bash $H/shot.sh $L-intro$i >/dev/null; done
  bash $H/ingame.sh; adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}; exit 0; fi
drive() { bash $H/pad.sh a $(( S + 6 )) & (sleep 4; bash $H/pad.sh stick -18000 0 1.2; sleep 6; bash $H/pad.sh stick 18000 0 1.2; sleep 6; bash $H/pad.sh stick -15000 0 1) >/dev/null 2>&1; wait; }
for r in $(seq 1 $N); do
  drive >/dev/null 2>&1 & sleep 2
  [ -n "$PROF" ] && (sleep $(( S / 2 )); adb shell "top -H -b -n 1 -d 2 -p \$(pidof ${EDEN_PKG:-dev.eden.eden_emulator})" | head -25 > $(dirname $H)/results/$L-r$r-top.txt) &
  python3 -I $H/bench.py $L-r$r $S 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '; echo " [r$r]"
  wait
  bash $H/ingame.sh || exit 2
done
bash $H/shot.sh $L-end >/dev/null
adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}
