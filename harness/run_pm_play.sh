#!/bin/bash
# run_pm_play.sh <label> [Section.key=value ...]: run_pm_bench.sh, then advance the opening dialogue (12 held A presses, 4 s apart) and
# take screenshots 0, 60 and 120 s later (shots/<label>-play{1,2,3}.png): checks that the game gets past the
# cutscene into the next scene.
H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash "$H/run_pm_bench.sh" "$L" "$@" || {
  rc=$?
  [ "$rc" -eq 3 ] || exit "$rc"
}
for i in $(seq 1 12); do bash $H/pad.sh a 0.3; sleep 4; done
bash $H/shot.sh $L-play1 >/dev/null; sleep 60
bash $H/shot.sh $L-play2 >/dev/null; sleep 60
bash $H/shot.sh $L-play3 >/dev/null
