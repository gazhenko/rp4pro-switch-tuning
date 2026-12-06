#!/bin/bash
# run_bf_bench.sh <label> [Section.key=value ...]
# Launch SM3DW+BF, pick Bowser's Fury on the mode selector (select_mode.sh), Resume -> last-used save,
# walk a bit, bench SECS (default 30) s. Never press up/down on the Resume/New Game menu.
set -e; H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; shift
python3 -I $H/setcfg.py "$@" | grep -v '^set ' || true
bash $H/launch.sh "Super Mario 3D World + Bowsers Fury [010028600EBDA000] [v0].nsp" >/dev/null
sleep 40; bash $H/select_mode.sh bf
# Resume is the default cursor on the BF menu; never press up/down here (wraps to New Game -> erase-save dialog)
bash $H/pad.sh a; sleep 25; bash $H/pad.sh a; sleep 4     # mode select -> Resume -> Load screen
# Load screen: keep the cursor on the last-used slot (the list wraps, so counting presses is unreliable)
adb exec-out screencap -p > $R/shots/$L-load.png; sips -Z 400 $R/shots/$L-load.png >/dev/null
bash $H/pad.sh a; sleep 40
bash $H/pad.sh stick 0 -32000 1.5; sleep 2
if [ -n "$PLAY" ]; then SECS=${SECS:-30} LOOPS=${LOOPS:-$(( ${SECS:-30} / 8 ))} bash $H/sm3dw_play.sh "$L"   # run/jump/strafe loop while benching
else python3 -I $H/bench.py "$L" ${SECS:-30} $R/results | head -1; fi
adb exec-out screencap -p > $R/shots/$L.png; sips -Z 640 $R/shots/$L.png >/dev/null
