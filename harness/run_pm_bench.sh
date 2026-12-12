#!/bin/bash
# run_pm_bench.sh <label> [Section.key=value ...]: Paper Mario: The Origami King. Boot to the title, one held A
# (input keyevents are too short for this game at <30 fps), check the opening, bench 15 s.
# Exit 3 skips the picker. The play and castle routes advance it with their normal inputs.
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash "$H/title.sh" "$L" "Paper Mario The Origami King [0100A3900C3E2000] [v0].nsp" 70 "$@" >/dev/null 2>&1 || exit 2
bash $H/pad.sh a 0.4; sleep 90
bash "$H/ingame.sh" || exit 2
bash "$H/shot.sh" "$L" >/dev/null
adb exec-out screencap | python3 -I "$H/pm_picker.py" || exit $?
[ -n "$TRACE" ] && adb shell setprop debug.eden.trace 1  # Eden RP4 frame trace (see run_la_bench.sh)
echo "$L: $(python3 -I $H/bench.py $L 15 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' ')"
if [ -n "$TRACE" ]; then
  R=$(dirname "$H"); adb shell setprop debug.eden.trace 0; P=${EDEN_PKG:-dev.eden.eden_emulator}; mkdir -p $R/results/trace/$L
  for f in rp4-trace.bin rp4-trace-threads.txt; do adb pull /sdcard/Android/data/$P/files/$f $R/results/trace/$L/ >/dev/null; done
fi
