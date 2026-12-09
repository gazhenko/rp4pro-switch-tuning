#!/bin/bash
# run_hades_bench.sh <label> [Section.key=value ...]
# Hades: boot, 6 A presses (title -> continue -> into the House/first room, as in survey_new.sh), then 30 s of
# running left/right and attacking (A) while benching. Uses EDEN_PKG like the other scripts; TRACE=1 as in run_la_bench.sh.
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash $H/title.sh $L "Hades [0100535012974000] [v0].nsp" ${BOOT_S:-60} "$@" >/dev/null
for i in 1 2 3 4 5 6; do bash $H/pad.sh a 0.2; sleep 7; done
bash $H/shot.sh $L-pre >/dev/null
( for i in $(seq 1 6); do bash $H/pad.sh stick 32000 0 2; bash $H/pad.sh a 0.2; bash $H/pad.sh stick -32000 0 2; bash $H/pad.sh stick 0 32000 1; done ) >/dev/null 2>&1 &
[ -n "$TRACE" ] && adb shell setprop debug.eden.trace 1
python3 -I $H/bench.py $L ${SECS:-30} 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '; echo
wait; bash $H/shot.sh $L-end >/dev/null
if [ -n "$TRACE" ]; then
  R=$(dirname "$H"); adb shell setprop debug.eden.trace 0; P=${EDEN_PKG:-dev.eden.eden_emulator}; mkdir -p $R/results/trace/$L
  for f in rp4-trace.bin rp4-trace-threads.txt; do adb pull /sdcard/Android/data/$P/files/$f $R/results/trace/$L/ >/dev/null; done
fi
