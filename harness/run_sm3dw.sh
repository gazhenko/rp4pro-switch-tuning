#!/bin/bash
# run_sm3dw.sh <label> [Section.key=value ...]
# Applies config deltas, launches SM3DW, goes to the 3D World title scene, benches 40 s.
set -e; H=$(dirname "$0"); R=$(dirname "$H"); L=$1; shift
python3 -I $H/setcfg.py "$@"
bash $H/launch.sh "Super Mario 3D World + Bowsers Fury [010028600EBDA000] [v0].nsp" >/dev/null
sleep 40; bash $H/pad.sh a; sleep 25
mkdir -p $R/shots; adb exec-out screencap -p > $R/shots/$L.png; sips -Z 640 $R/shots/$L.png >/dev/null
python3 -I $H/bench.py "$L" 40 | head -1
