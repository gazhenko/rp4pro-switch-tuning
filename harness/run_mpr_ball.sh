#!/bin/bash
# run_mpr_ball.sh <label>: Metroid Prime Remastered, new game to the Frigate Orpheon landing pad (run_mpr_bench navigation),
# then benches SECS (default 20) rolling in Morph Ball (Y) and SECS walking in first person. EDEN_PKG selects the app.
H=$(cd "$(dirname "$0")" && pwd); L=$1; S=${SECS:-20}
bash $H/title.sh $L "Metroid Prime Remastered [010012101468C000][v0].nsp" ${BOOT_S:-75} >/dev/null
for i in 1 2 3 4 5 6 7; do bash $H/pad.sh a 0.2; sleep 6; done
sleep 25; bash $H/pad.sh start 0.2; sleep ${CUT_S:-95}
roll() { for k in 1 2 3 4; do bash $H/pad.sh stick 0 -32767 2; bash $H/pad.sh stick 32767 0 1.5; bash $H/pad.sh stick 0 32767 2; bash $H/pad.sh stick -32767 0 1.5; done; }
b() { python3 -I $H/bench.py $L-$1 $S 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '; echo " [$1]"; }
sleep 5; bash $H/pad.sh y 0.2; sleep 1; roll >/dev/null 2>&1
roll >/dev/null 2>&1 & b ball; wait; bash $H/shot.sh $L-ball >/dev/null
bash $H/pad.sh y 0.2; sleep 2
roll >/dev/null 2>&1 & b fp; wait; bash $H/shot.sh $L-fp >/dev/null
adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}
