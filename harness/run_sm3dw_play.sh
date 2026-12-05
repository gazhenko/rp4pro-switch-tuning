#!/bin/bash
# run_sm3dw_play.sh <label> [Section.key=value ...]
# Applies config deltas, launches SM3DW, enters World 1-1 from the save (Mario parked on 1-1), benches gameplay.
set -e; H=$(dirname "$0"); R=$(dirname "$H"); L=$1; shift; D=/dev/input/event3
python3 -I $H/setcfg.py "$@"
bash $H/launch.sh "Super Mario 3D World + Bowsers Fury [010028600EBDA000] [v0].nsp" >/dev/null
sleep 40; if [ -n "$SEL_LEFT" ]; then bash $H/pad.sh left; sleep 2; fi; bash $H/pad.sh a; sleep 20; bash $H/pad.sh a; sleep 5
adb shell "sendevent $D 1 310 1; sendevent $D 1 311 1; sendevent $D 0 0 0; sleep 0.3; sendevent $D 1 310 0; sendevent $D 1 311 0; sendevent $D 0 0 0"
sleep 1; bash $H/pad.sh a; sleep 15
mkdir -p $R/shots; adb exec-out screencap -p > $R/shots/$L-map.png; sips -Z 640 $R/shots/$L-map.png >/dev/null
bash $H/pad.sh a; sleep 15
SECS=${SECS:-35} LOOPS=${LOOPS:-3} $H/sm3dw_play.sh "$L"
adb exec-out screencap -p > $R/shots/$L.png; sips -Z 640 $R/shots/$L.png >/dev/null
