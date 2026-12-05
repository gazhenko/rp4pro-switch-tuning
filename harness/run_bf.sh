#!/bin/bash
# run_bf.sh <label> [Section.key=value ...]: launch SM3DW+BF, enter Bowser's Fury from the save, screenshot after load
set -e; H=$(dirname "$0"); L=$1; shift
python3 -I $H/setcfg.py "$@"
bash $H/launch.sh "Super Mario 3D World + Bowsers Fury [010028600EBDA000] [v0].nsp" >/dev/null
sleep 40; bash $H/pad.sh right; sleep 2; bash $H/pad.sh a; sleep 12; bash $H/pad.sh a; sleep 35
bash $H/pad.sh stick 0 -32000 1.5; sleep 3
bash $H/shot.sh "$L" 0
