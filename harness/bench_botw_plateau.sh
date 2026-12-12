#!/usr/bin/env bash
# With the device reserved, load the Great Plateau autosave after the map tutorial.
# Face the trees with the Temple of Time to the left and the low rock ahead.
# Usage: bash harness/bench_botw_plateau.sh <new-label>
# Check both screenshots for the HUD, camera angle and any tutorial prompts.
set -eu
H=$(cd "$(dirname "$0")" && pwd)
R=$(dirname "$H")
L=${1:?supply a benchmark label}
export EDEN_PKG=${EDEN_PKG:-dev.eden.eden_emulator.rp4}
case "$L" in *[!a-zA-Z0-9_-]*|'') echo 'Invalid label' >&2; exit 2;; esac
test ! -e "$R/shots/$L-pre.png" || { echo 'Choose a new label' >&2; exit 2; }
in_game() {
    adb shell 'dumpsys activity activities | grep topResumedActivity' |
        grep -F "$EDEN_PKG/" | grep -q EmulationActivity
}
check_title() {
    adb shell "grep 'Load: Loading .* (0100' /sdcard/Android/data/$EDEN_PKG/files/log/eden_log.txt | tail -1" |
        grep -iq '01007EF00011E000'
}
walk() {
    for step in 1 2 3; do
        bash "$H/pad.sh" stick 27000 0 1.5
        bash "$H/pad.sh" stick -27000 0 3
        bash "$H/pad.sh" stick 27000 0 1.5
    done
}
in_game && check_title || { echo 'Load Breath of the Wild in Eden RP4 first' >&2; exit 2; }
bash "$H/shot.sh" "$L-pre" 0.1 >/dev/null
walk &
mover=$!
score=$(python3 -I "$H/bench.py" "$L" 20) || { wait "$mover"; exit 1; }
wait "$mover"
in_game || { echo 'Game left the foreground. Discard this run.' >&2; exit 1; }
bash "$H/shot.sh" "$L-end" 0.2 >/dev/null
printf '%s\n' "$score"
