#!/bin/bash
# run_smbw_bench.sh <label> [Section.key=value ...]
# Super Mario Bros. Wonder: boot, L+R, A (title), A (one player), A (random character), A (OK), then bench 30 s
# of the Flower Kingdom opening while advancing its dialogue. Same scene as the 2026-12-07 survey.
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift; D=/dev/input/event3
bash $H/title.sh $L "Super Mario Bros. Wonder [010015100B514000][USA][v100].nsp" 70 "$@" >/dev/null
adb shell "sendevent $D 1 310 1; sendevent $D 1 311 1; sendevent $D 0 0 0; sleep 0.3; sendevent $D 1 310 0; sendevent $D 1 311 0; sendevent $D 0 0 0"
sleep 6; bash $H/pad.sh a; sleep 10; bash $H/pad.sh a; sleep 6; bash $H/pad.sh a; sleep 12; bash $H/pad.sh a; sleep 15
bash $H/shot.sh $L-start >/dev/null
( for i in $(seq 1 10); do bash $H/pad.sh a; sleep 2.5; done ) &
[ -n "$TRACE" ] && adb shell setprop debug.eden.trace 1
python3 -I $H/bench.py $L ${SECS:-30} 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '; echo
wait; bash $H/shot.sh $L-end >/dev/null
if [ -n "$TRACE" ]; then
  R=$(dirname "$H"); adb shell setprop debug.eden.trace 0; P=${EDEN_PKG:-dev.eden.eden_emulator}; mkdir -p $R/results/trace/$L
  for f in rp4-trace.bin rp4-trace-threads.txt; do adb pull /sdcard/Android/data/$P/files/$f $R/results/trace/$L/ >/dev/null; done
fi
