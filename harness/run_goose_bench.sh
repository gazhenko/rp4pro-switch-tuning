#!/bin/bash
# run_goose_bench.sh <label> [Section.key=value ...]
# Untitled Goose Game: Begin -> Save 01 -> walk the goose around the garden start for a 30 s bench.
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash $H/title.sh $L "Untitled Goose Game [010082400BCC6000][v0].nsp" 50 "$@" >/dev/null
bash $H/pad.sh a 0.2; sleep 5; bash $H/pad.sh a 0.2; sleep ${LOAD_S:-25}
for i in 1 2 3; do bash $H/pad.sh a 0.2; sleep 2; done
bash $H/pad.sh y 0.2; sleep 3; bash $H/shot.sh $L-spawn >/dev/null
( for k in 1 2 3; do bash $H/pad.sh stick 0 -32767 2; bash $H/pad.sh stick 32767 0 2; bash $H/pad.sh stick 0 32767 2; bash $H/pad.sh stick -32767 0 2; done ) &
python3 -I $H/bench.py $L ${SECS:-30} 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '; echo
wait; bash $H/shot.sh $L-end >/dev/null
