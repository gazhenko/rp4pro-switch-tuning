#!/bin/bash
# run_pbd_bench.sh <label> [Section.key=value ...]
# Pokemon Brilliant Diamond: launch, skip intro movie, Continue (save in Lucas's bedroom), walk a loop, bench 30 s.
# Needs a save made in the bedroom (new game -> first room -> R -> Yes). Per-game config sets speed_limit=200.
set -e; H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash $H/title.sh $L "Pokemon Brilliant Diamond [0100000011D90000][v0](eShop).nsp" ${BOOT_S:-55} "$@" >/dev/null
sleep ${SHADER_S:-0}
for i in 1 2 3; do bash $H/pad.sh a 0.1; sleep 5; done; sleep 10
(for k in 1 2 3 4; do bash $H/pad.sh stick -32767 0 2; bash $H/pad.sh stick 0 32767 1.5; bash $H/pad.sh stick 32767 0 2; bash $H/pad.sh stick 0 -32767 1.5; done) &
sleep 3; python3 $H/bench.py $L 30 2>&1 | tail -2 | head -1; wait; bash $H/shot.sh $L-end >/dev/null
