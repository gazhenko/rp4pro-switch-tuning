#!/bin/bash
# STATUS (2026-12-11): not reliable yet. MK8D remembers the last menu choice (mode, Solo/View Ghost), so a fixed
# button sequence lands in Grand Prix on the next run; the first run (59.3 / 59.8) drove into a wall. Needs menu
# checks by screenshot before it can replace run_mk8d_race.sh.
# run_mk8d_tt.sh <label>: Mario Kart 8 Deluxe Time Trial (solo, no AI karts or items, so runs repeat far better than
# the Grand Prix bench): title (L+R) -> Mii (2nd) -> Single Player -> Time Trials -> defaults (Mario, standard kart,
# 150cc, Mushroom Cup, Mario Kart Stadium) -> Solo Race -> OK. Then drives from the start (A held, the same steering
# each run) and benches N (default 2) windows of SECS (default 25) s. The first window starts at the line.
# EDEN_PKG selects the app.
H=$(cd "$(dirname "$0")" && pwd); L=$1; S=${SECS:-25}; N=${N:-2}
LR() { adb shell "sendevent /dev/input/event3 1 310 1; sendevent /dev/input/event3 1 311 1; sendevent /dev/input/event3 0 0 0; sleep 0.3; sendevent /dev/input/event3 1 310 0; sendevent /dev/input/event3 1 311 0; sendevent /dev/input/event3 0 0 0"; }
bash $H/title.sh $L "Mario Kart 8 Deluxe [0100152000022000][v0].nsp" ${BOOT_S:-60} >/dev/null
bash $H/pad.sh a 0.2; sleep 4; LR; sleep 8
bash $H/pad.sh right; sleep 1; bash $H/pad.sh a 0.2; sleep 6        # Mii -> Single Player
bash $H/pad.sh down; sleep 1; bash $H/pad.sh a 0.2; sleep 4         # Time Trials
for i in 1 2 3 4 5 6 7; do bash $H/pad.sh a 0.2; sleep 4; done     # character, kart, cup, course, Solo Race
bash $H/pad.sh a 0.2; sleep 12                                       # Start Time Trial? OK
bash $H/shot.sh $L-start >/dev/null
bash $H/ingame.sh || exit 2
# A held for the whole bench, same steering sequence each run (Mario Kart Stadium's first turns).
( bash $H/pad.sh a $(( S * N + 8 )) ) >/dev/null 2>&1 &
( sleep 7; bash $H/pad.sh stick -20000 0 1.5; sleep 4; bash $H/pad.sh stick 20000 0 1.2; sleep 5; bash $H/pad.sh stick -16000 0 1.2; sleep 6; bash $H/pad.sh stick 18000 0 1.5; sleep 6; bash $H/pad.sh stick -18000 0 1.2 ) >/dev/null 2>&1 &
for r in $(seq 1 $N); do
  python3 -I $H/bench.py $L-r$r $S 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '; echo " [r$r]"
done
wait
bash $H/shot.sh $L-end >/dev/null
adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}
