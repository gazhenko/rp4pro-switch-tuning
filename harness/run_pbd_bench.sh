#!/bin/bash
# run_pbd_bench.sh <label> [Section.key=value ...]
# Pokemon Brilliant Diamond: launch, skip intro movie, Continue (save in Lucas's bedroom), walk a loop, bench 30 s.
# Needs a save made in the bedroom (new game -> first room -> R -> Yes). Per-game config sets speed_limit=200.
set -e; H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash $H/title.sh $L "Pokemon Brilliant Diamond [0100000011D90000][v0](eShop).nsp" ${BOOT_S:-55} "$@" >/dev/null
sleep ${SHADER_S:-0}
for i in 1 2 3; do bash $H/pad.sh a 0.1; sleep 5; done; sleep 10
(for k in 1 2 3 4; do bash $H/pad.sh stick -32767 0 2; bash $H/pad.sh stick 0 32767 1.5; bash $H/pad.sh stick 32767 0 2; bash $H/pad.sh stick 0 -32767 1.5; done) &
sleep 3; [ -n "$TRACE" ] && adb shell setprop debug.eden.trace 1  # Eden RP4 frame trace (see run_la_bench.sh)
python3 $H/bench.py $L ${SECS:-30} 2>&1 | tail -2 | head -1; wait; bash $H/shot.sh $L-end >/dev/null
if [ -n "$TRACE" ]; then
  R=$(dirname "$H"); adb shell setprop debug.eden.trace 0; P=${EDEN_PKG:-dev.eden.eden_emulator}; mkdir -p $R/results/trace/$L
  for f in rp4-trace.bin rp4-trace-threads.txt; do adb pull /sdcard/Android/data/$P/files/$f $R/results/trace/$L/ >/dev/null; done
fi
