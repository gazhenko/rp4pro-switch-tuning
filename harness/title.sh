#!/bin/bash
# title.sh <label> "<file in Games/roms/switch>" [wait_s] [Section.key=value ...]
# Generic library survey: apply config deltas, launch a title, wait, screenshot (shots/<label>-boot.png).
# Menu navigation and benching are done per title with pad.sh / bench.py.
set -e; H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; F=$2; W=${3:-45}; shift 3 || shift $#
[ $# -gt 0 ] && python3 -I $H/setcfg.py "$@" | grep -v '^set ' || true
adb shell input keyevent WAKEUP; adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}; sleep 2
bash $H/launch.sh "$F" >/dev/null
sleep $W
mkdir -p $R/shots; adb exec-out screencap -p > $R/shots/$L-boot.png; sips -Z 640 $R/shots/$L-boot.png >/dev/null
echo $R/shots/$L-boot.png
