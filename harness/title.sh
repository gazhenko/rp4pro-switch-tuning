#!/bin/bash
# title.sh <label> "<file in Games/roms/switch>" [wait_s] [Section.key=value ...]
# Generic library survey: apply config deltas, launch a title, wait, screenshot (shots/<label>-boot.png).
# Menu navigation and benching are done per title with pad.sh / bench.py.
set -e; H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; F=$2; W=${3:-45}; shift 3 || shift $#
[ $# -gt 0 ] && python3 -I $H/setcfg.py "$@" | grep -v '^set ' || true
adb shell input keyevent WAKEUP; adb shell am force-stop dev.eden.eden_emulator; adb shell am force-stop dev.eden.eden_emulator.rp4; sleep 2
# Open the game list first: Eden registers updates (deep scan of updates/) only when the list scans.
adb shell monkey -p ${EDEN_PKG:-dev.eden.eden_emulator} -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; sleep ${LIST_S:-15}
bash $H/launch.sh "$F" >/dev/null
sleep $W
mkdir -p $R/shots; adb exec-out screencap -p > $R/shots/$L-boot.png; sips -Z 640 $R/shots/$L-boot.png >/dev/null
echo $R/shots/$L-boot.png
