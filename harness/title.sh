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
# 2026-12-11: Eden once reopened the previous game instead of this one (Animal Crossing benched as Paper Mario).
# Check the booted title ID in Eden's log; on a mismatch stop Eden so the bench can't record the wrong game.
TID=$(printf '%s' "$F" | grep -oiE '0100[0-9a-f]{12}' | head -1 | tr a-f A-F)
# Off by default (WRONG_GAME_CHECK=1 turns it on): Eden does not rewrite the per-game ini on every start, so a
# config edited minutes earlier (harness/pgcfg.py) made this stop the right game (2026-12-11).
if [ -n "$TID" ] && [ "${WRONG_GAME_CHECK:-0}" = 1 ]; then
  # Eden rewrites custom/<TID>.ini when that game starts (its log is buffered, so it can't be checked yet).
  # Games without a per-game config can't be checked this way (no file is written for them).
  AGE=$(adb shell "f=/sdcard/Android/data/${EDEN_PKG:-dev.eden.eden_emulator}/files/config/custom/$TID.ini; [ -f \$f ] && echo \$(( \$(date +%s) - \$(stat -c %Y \$f) )) || echo 0" | tr -d '\r')
  if [ "${AGE:-0}" -gt $(( W + 90 )) ]; then
    echo "title.sh: WRONG GAME (expected $TID, its config is ${AGE}s old), stopping Eden" | tee -a $R/results/wrong-game.log >&2
    adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}
  fi
fi
mkdir -p $R/shots; adb exec-out screencap -p > $R/shots/$L-boot.png; sips -Z 640 $R/shots/$L-boot.png >/dev/null
echo $R/shots/$L-boot.png
