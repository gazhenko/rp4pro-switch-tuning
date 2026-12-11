#!/bin/bash
# run_totk_bench.sh <label> [Section.key=value ...]: Tears of the Kingdom: boot, A presses through the title screen (Continue) into the
# opening cave, then a 20 s bench with Link walking (screenshots <label>-{pre,end}.png).
# TRACE=1 records the Eden RP4 frame trace (results/trace/<label>). THR=<dir> also samples per-thread CPU during the bench. EDEN_PKG selects the app.
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift; P=${EDEN_PKG:-dev.eden.eden_emulator}
bash $H/title.sh $L "The Legend of Zelda Tears of the Kingdom [0100F2C0115B6000][v0].xci" ${BOOT_S:-100} "$@" >/dev/null
for i in $(seq 1 ${APRESS:-5}); do bash $H/pad.sh a 0.2; sleep 7; done
bash $H/shot.sh $L-pre >/dev/null
(for i in $(seq 1 ${WALK:-3}); do bash $H/pad.sh stick 0 -32000 3; bash $H/pad.sh stick 32000 0 1.5; bash $H/pad.sh stick 0 32000 1.5; done) >/dev/null 2>&1 &
[ -n "$THR" ] && { mkdir -p $THR; bash ${THR_SH:-$H/../tools/thr.sh} $P 15 $THR > $THR/threads.txt 2>&1 & }
[ -n "$TRACE" ] && adb shell setprop debug.eden.trace 1
echo "$L: $(python3 -I $H/bench.py $L ${SECS:-20} 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' ')"
wait; bash $H/shot.sh $L-end >/dev/null
if [ -n "$TRACE" ]; then
  R=$(dirname "$H"); adb shell setprop debug.eden.trace 0; mkdir -p $R/results/trace/$L
  for f in rp4-trace.bin rp4-trace-threads.txt; do adb pull /sdcard/Android/data/$P/files/$f $R/results/trace/$L/ >/dev/null; done
fi
adb shell am force-stop $P
