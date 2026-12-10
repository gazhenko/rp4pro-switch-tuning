#!/bin/bash
# run_mpr_bench.sh <label> [Section.key=value ...]: Metroid Prime Remastered, new game on slot 1 (no save needed),
# Normal difficulty, through the landing cutscene to the Frigate Orpheon landing pad, then walk forward into the
# frigate entrance and bench SECS (default 25) while walking/strafing and firing. EDEN_PKG selects the app.
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash $H/title.sh $L "Metroid Prime Remastered [010012101468C000][v0].nsp" ${BOOT_S:-75} "$@" >/dev/null
for i in 1 2 3 4 5 6 7; do bash $H/pad.sh a 0.2; sleep 6; done
sleep 25; bash $H/pad.sh start 0.2; sleep ${CUT_S:-95}
bash $H/shot.sh $L-pre >/dev/null
bash $H/pad.sh stick 0 -32767 8
(for k in 1 2 3 4 5; do bash $H/pad.sh stick 0 -32767 2; bash $H/pad.sh a 0.2; bash $H/pad.sh stick 25000 -20000 1.5; bash $H/pad.sh stick -25000 -20000 1.5; done) >/dev/null 2>&1 &
python3 -I $H/bench.py $L ${SECS:-25} 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '; echo
wait; bash $H/shot.sh $L-end >/dev/null
adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}
