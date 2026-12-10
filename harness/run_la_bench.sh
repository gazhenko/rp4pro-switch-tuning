#!/bin/bash
# run_la_bench.sh <label> [Section.key=value ...]
# Link's Awakening: boot, L+R at the title, load the Autosave slot (Mabe Village), walk around for a 30 s bench.
# Needs an Autosave in Mabe Village (made on 2026-12-07). Prints the bench JSON summary.
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; shift
D=/dev/input/event3
bash $H/title.sh $L "The Legend of Zelda Link’s Awakening [01006BB00C6F0000][v0].nsp" 45 "$@" >/dev/null
bash $H/pad.sh a 0.3; sleep 5; bash $H/pad.sh start; sleep 6
adb shell "sendevent $D 1 310 1; sendevent $D 1 311 1; sendevent $D 0 0 0; sleep 0.3; sendevent $D 1 310 0; sendevent $D 1 311 0; sendevent $D 0 0 0"
sleep 5
for i in 1 2 3; do bash $H/pad.sh down; sleep 0.6; done
bash $H/pad.sh a 0.3; sleep 2; bash $H/pad.sh a 0.3; sleep ${LOAD_S:-25}
bash $H/shot.sh $L-spawn >/dev/null
( bash $H/pad.sh stick 0 32767 1.5; for k in 1 2 3; do bash $H/pad.sh stick -32767 0 3; bash $H/pad.sh stick 0 32767 1.5; bash $H/pad.sh stick 32767 0 3; bash $H/pad.sh stick 0 -32767 1.5; done ) &
# REC=1: also screen-record 25 s of the walk (to check for artifacts), pulled to results/rec/<label>.mp4
# TRACE=1 (Eden RP4 build only): record 10 s of the frame-pipeline trace, pulled to results/trace/<label>/
[ -n "$TRACE" ] && adb shell setprop debug.eden.trace 1
[ -n "$REC" ] && adb shell "screenrecord --time-limit 25 --bit-rate 16000000 /sdcard/la-rec.mp4" &
python3 -I $H/bench.py $L ${SECS:-30} 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg|gpu_mhz_avg|gpu_mhz_min)": [0-9.]+' | tr '\n' ' '; echo
wait; bash $H/shot.sh $L-end >/dev/null
[ -n "$REC" ] && { mkdir -p $R/results/rec; adb pull /sdcard/la-rec.mp4 $R/results/rec/$L.mp4 >/dev/null; }
if [ -n "$TRACE" ]; then
  adb shell setprop debug.eden.trace 0; P=${EDEN_PKG:-dev.eden.eden_emulator}; mkdir -p $R/results/trace/$L
  for f in rp4-trace.bin rp4-trace-threads.txt; do adb pull /sdcard/Android/data/$P/files/$f $R/results/trace/$L/ >/dev/null; done
fi
