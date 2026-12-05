#!/bin/bash
# run_bf_bench.sh <label> [Section.key=value ...]
# Launch SM3DW+BF with the mode selector already on Bowser's Fury (it remembers the last mode;
# set SEL_RIGHT=1 to flip from 3D World), enter the save, walk a bit, bench SECS (default 30) s.
set -e; H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; shift
python3 -I $H/setcfg.py "$@" | grep -v '^set ' || true
bash $H/launch.sh "Super Mario 3D World + Bowsers Fury [010028600EBDA000] [v0].nsp" >/dev/null
sleep 40; if [ -n "$SEL_RIGHT" ]; then bash $H/pad.sh right; sleep 2; fi
bash $H/pad.sh a; sleep 12; bash $H/pad.sh a; sleep 40
bash $H/pad.sh stick 0 -32000 1.5; sleep 2
python3 -I $H/bench.py "$L" ${SECS:-30} $R/results | head -1
adb exec-out screencap -p > $R/shots/$L.png; sips -Z 640 $R/shots/$L.png >/dev/null
