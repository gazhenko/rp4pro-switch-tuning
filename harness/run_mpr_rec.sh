#!/bin/bash
# run_mpr_rec.sh <label> [Section.key=value ...]: Metroid Prime Remastered, new game (run_mpr_bench navigation) to the
# Frigate Orpheon landing pad, then walks in, fires, and toggles the Morph Ball (Y) while it benches SECS (default 50)
# and screen-records it. Counts frames with saturated magenta/blue garbage pixels (tools/magenta.py, needs numpy).
# Recording goes to results/rec/<label>.mp4 (gitignored). EDEN_PKG selects the app.
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; shift
bash $H/title.sh $L "Metroid Prime Remastered [010012101468C000][v0].nsp" ${BOOT_S:-75} "$@" >/dev/null
for i in 1 2 3 4 5 6 7; do bash $H/pad.sh a 0.2; sleep 6; done
sleep 25; bash $H/pad.sh start 0.2; sleep ${CUT_S:-95}
bash $H/shot.sh $L-pre >/dev/null
bash $H/pad.sh stick 0 -32767 8
adb shell "screenrecord --time-limit ${SECS:-50} --bit-rate 16000000 /sdcard/mpr-rec.mp4" &
(for k in 1 2 3 4; do
   bash $H/pad.sh stick 0 -32767 2; bash $H/pad.sh a 0.2; bash $H/pad.sh stick 25000 -20000 1.5
   bash $H/pad.sh y 0.2; sleep 0.5; bash $H/pad.sh stick 0 -32767 3; bash $H/pad.sh stick -25000 -20000 1.5
   bash $H/shot.sh $L-ball$k >/dev/null; bash $H/pad.sh y 0.2; sleep 1
 done) >/dev/null 2>&1 &
python3 -I $H/bench.py $L ${SECS:-50} 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg|gpu_mhz_avg)": [0-9.]+' | tr '\n' ' '; echo
wait; bash $H/shot.sh $L-end >/dev/null
adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}
mkdir -p $R/results/rec; adb pull /sdcard/mpr-rec.mp4 $R/results/rec/$L.mp4 >/dev/null
${PY:-python3} -I $R/tools/magenta.py $R/results/rec/$L.mp4 | head -1
