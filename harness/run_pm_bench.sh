#!/bin/bash
# run_pm_bench.sh <label> [Section.key=value ...]: Paper Mario: The Origami King. Boot to the title, one held A
# (input keyevents are too short for this game at <30 fps), wait for the opening cutscene, bench 15 s.
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash $H/title.sh $L "Paper Mario The Origami King [0100A3900C3E2000] [v0].nsp" 70 "$@" >/dev/null 2>&1
bash $H/pad.sh a 0.4; sleep 90
bash $H/shot.sh $L >/dev/null
echo "$L: $(python3 -I $H/bench.py $L 15 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' ')"
