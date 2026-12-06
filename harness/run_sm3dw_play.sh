#!/bin/bash
# run_sm3dw_play.sh <label> [Section.key=value ...]
# Applies config deltas, launches SM3DW, enters World 1-1 from the save (Mario parked on 1-1), benches gameplay.
set -e; H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; shift; D=/dev/input/event3
python3 -I $H/setcfg.py "$@"
bash $H/launch.sh "Super Mario 3D World + Bowsers Fury [010028600EBDA000] [v0].nsp" >/dev/null
sleep 40; bash $H/select_mode.sh 3dw; bash $H/pad.sh a; sleep 20; bash $H/pad.sh a; sleep 5
adb shell "sendevent $D 1 310 1; sendevent $D 1 311 1; sendevent $D 0 0 0; sleep 0.3; sendevent $D 1 310 0; sendevent $D 1 311 0; sendevent $D 0 0 0"
sleep 1; bash $H/pad.sh a; sleep 15
mkdir -p $R/shots; adb exec-out screencap -p > $R/shots/$L-map.png; sips -Z 640 $R/shots/$L-map.png >/dev/null
# MAP_BENCH=1: bench the World 1 map instead (Mario idle on the map, no input), then stop.
if [ -n "${MAP_BENCH:-}" ]; then python3 -I $H/bench.py "$L" ${SECS:-30} | head -1; exit 0; fi
# Enter 1-1. Mario is parked just below the 1-1 node, so until 2026-12-06 the A press here did nothing
# and the bench's own first stick-up + jump entered the level: every SM3DW result before then measured
# ~6 s of world map + ~4 s of "WORLD 1-1" title card + ~25 s of gameplay. ENTER=old keeps that behaviour
# for comparisons. The default walks onto the node and presses A until the title card shows (GPU load
# drops below 25 %), then waits LEVEL_WAIT s, so the bench measures 1-1 gameplay only.
if [ "${ENTER:-}" = old ]; then bash $H/pad.sh a; sleep ${LEVEL_WAIT:-15}
else
  bash $H/pad.sh stick 0 -32000 1.5; sleep 0.5   # Mario is parked just below the 1-1 node
  for try in 1 2 3 4; do
    bash $H/pad.sh a 0.4; sleep 2.5
    g=$(adb shell cat /sys/module/ged/parameters/gpu_loading | tr -d '\r')
    [ "${g:-100}" -lt 25 ] && break
  done
  echo "entered 1-1 after $try press(es), gpu_loading=$g" >&2
  sleep ${LEVEL_WAIT:-20}
fi
SECS=${SECS:-35} LOOPS=${LOOPS:-3} $H/sm3dw_play.sh "$L"
adb exec-out screencap -p > $R/shots/$L.png; sips -Z 640 $R/shots/$L.png >/dev/null
