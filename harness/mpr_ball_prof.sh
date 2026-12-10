#!/bin/bash
# mpr_ball_prof.sh <label>: Eden RP4 pass profile of Metroid's Morph Ball vs first person on the Frigate Orpheon landing pad.
# Boots with debug.eden.gpuprof=1, goes to the landing pad (run_mpr_bench navigation), then records a 10 s trace while
# rolling in Morph Ball (Y) and a 10 s trace in first person. Traces go to results/trace/<label>-{ball,fp}/.
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; P=${EDEN_PKG:-dev.eden.eden_emulator.rp4}; export EDEN_PKG=$P
adb shell setprop debug.eden.gpuprof 1
bash $H/title.sh $L "Metroid Prime Remastered [010012101468C000][v0].nsp" ${BOOT_S:-75} >/dev/null
for i in 1 2 3 4 5 6 7; do bash $H/pad.sh a 0.2; sleep 6; done
sleep 25; bash $H/pad.sh start 0.2; sleep ${CUT_S:-95}
roll() { for k in 1 2 3; do bash $H/pad.sh stick 0 -32767 2; bash $H/pad.sh stick 32767 0 1.5; bash $H/pad.sh stick 0 32767 2; bash $H/pad.sh stick -32767 0 1.5; done; }
trace() {
  adb shell rm -f /sdcard/Android/data/$P/files/rp4-trace.bin; adb shell setprop debug.eden.trace 1
  roll >/dev/null 2>&1 & python3 -I $H/bench.py $L-$1 12 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '; echo
  wait; adb shell setprop debug.eden.trace 0; sleep 2; mkdir -p $R/results/trace/$L-$1
  for f in rp4-trace.bin rp4-trace-threads.txt; do adb pull /sdcard/Android/data/$P/files/$f $R/results/trace/$L-$1/ >/dev/null; done
}
bash $H/pad.sh y 0.2; sleep 1; roll >/dev/null 2>&1; trace ball; bash $H/shot.sh $L-ball >/dev/null
bash $H/pad.sh y 0.2; sleep 2; trace fp; bash $H/shot.sh $L-fp >/dev/null
adb shell setprop debug.eden.gpuprof 0; adb shell am force-stop $P
