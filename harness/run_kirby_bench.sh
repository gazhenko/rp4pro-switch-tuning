#!/bin/bash
# run_kirby_bench.sh <label> [Section.key=value ...]: Kirby from boot (online prompt -> "Do Not Use") into the first
# island, 20 s bench while running left/right (same route as kirby_sdb.sh, without the shaderdb capture).
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash $H/title.sh $L "Kirby and the Forgotten Land [01004D300C5AE000][v0](eShop).nsp" 60 "$@" >/dev/null
for i in $(seq 1 30); do bash $H/pad.sh a 0.25; sleep 4; done
bash $H/pad.sh left 0.3; sleep 1; bash $H/pad.sh a 0.3; sleep 6
for i in $(seq 1 35); do bash $H/pad.sh a 0.25; sleep 4; done
bash $H/shot.sh $L >/dev/null
(for k in 1 2 3 4 5 6; do bash $H/pad.sh stick -32000 0 2; bash $H/pad.sh stick 32000 0 2; done) >/dev/null 2>&1 &
[ -n "$TRACE" ] && adb shell setprop debug.eden.trace 1  # Eden RP4 frame trace (see run_la_bench.sh)
echo "$L: $(python3 -I $H/bench.py $L 20 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' ')"; wait
if [ -n "$TRACE" ]; then
  R=$(dirname "$H"); adb shell setprop debug.eden.trace 0; P=${EDEN_PKG:-dev.eden.eden_emulator}; mkdir -p $R/results/trace/$L
  for f in rp4-trace.bin rp4-trace-threads.txt; do adb pull /sdcard/Android/data/$P/files/$f $R/results/trace/$L/ >/dev/null; done
fi
