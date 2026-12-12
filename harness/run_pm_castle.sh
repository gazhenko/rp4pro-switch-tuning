#!/bin/bash
# run_pm_castle.sh <label> [Section.key=value ...]: Paper Mario's heaviest early scene. Opening as in run_pm_bench.sh,
# 12 held A presses through the opening dialogue, then A x3 every ~10 s through the drive to Peach's Castle (~95 s),
# then a 20 s bench standing in the castle courtyard (screenshots <label>-castle-{pre,end}.png). TRACE=1 as elsewhere.
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash "$H/run_pm_bench.sh" "$L" "$@" >/dev/null || {
  rc=$?
  [ "$rc" -eq 3 ] || exit "$rc"
}
for i in $(seq 1 12); do bash $H/pad.sh a 0.3; sleep 4; done
for k in $(seq 1 10); do for j in 1 2 3; do bash $H/pad.sh a 0.3; sleep 2; done; sleep 2; done
bash "$H/ingame.sh" || exit 2
bash "$H/shot.sh" "$L-castle-pre" >/dev/null
adb exec-out screencap | python3 -I "$H/pm_picker.py" || exit $?
[ -n "$TRACE" ] && adb shell setprop debug.eden.trace 1
echo "$L: $(python3 -I $H/bench.py $L-castle ${SECS:-20} 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' ')"
bash $H/shot.sh $L-castle-end >/dev/null
if [ -n "$TRACE" ]; then
  R=$(dirname "$H"); adb shell setprop debug.eden.trace 0; P=${EDEN_PKG:-dev.eden.eden_emulator}; mkdir -p $R/results/trace/$L
  for f in rp4-trace.bin rp4-trace-threads.txt; do adb pull /sdcard/Android/data/$P/files/$f $R/results/trace/$L/ >/dev/null; done
fi
