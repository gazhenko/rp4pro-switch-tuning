#!/usr/bin/env bash
# Start just after loading the village road autosave on a test copy.
# Face the gate of Impa's house. Run with the normal device lock held.
# Usage: bash harness/bench_botw_kakariko.sh <new-label> gate|road
# For the shorter final turn on the road, set BOTW_ROAD_TURN_SECONDS=0.37.
# Use the same turn for both sides of a comparison. The original uses 0.47 s.
# Check the before and after shots. Turning speed can vary with frame rate.
# Set BOTW_HUD_PYTHON to a Python with Pillow to flag a missing HUD after both walks.
# Compare two launches offline with Pillow and NumPy from the repository root.
# python3 -I harness/botw_kakariko_view.py --walks shots/<reference> shots/<candidate>
set -eu
H=$(cd "$(dirname "$0")" && pwd)
root=$(dirname "$H")
label=${1:?supply a benchmark label}
view=${2:?choose gate or road}
export EDEN_PKG=dev.eden.eden_emulator.rp4
case "$label" in *[!a-zA-Z0-9_-]*|'') echo "Invalid label" >&2; exit 2;; esac
case "$view" in gate|road) ;; *) echo "Choose gate or road" >&2; exit 2;; esac
if compgen -G "$root/shots/$label-*.png" >/dev/null ||
   compgen -G "$root/results/bench-$label-*.json" >/dev/null; then
    echo "Use a fresh label" >&2
    exit 2
fi

check_game() {
    owner=$(adb shell cat /data/local/tmp/bench.lock)
    test "${owner%%:*}" = "${DEVLOCK_OWNER:-switch-tuning}"
    adb shell 'dumpsys activity activities | grep topResumedActivity' |
        grep -F "$EDEN_PKG/" | grep -q EmulationActivity
    adb shell "grep 'Load: Loading .* (0100' /sdcard/Android/data/$EDEN_PKG/files/log/eden_log.txt | tail -1" |
        grep -iq '01007EF00011E000'
}

turn() {
    sleep "$1"
    check_game
    bash "$H/pad.sh" rstick 32000 0 "$2"
    bash "$H/shot.sh" "$label-$3" 1 >/dev/null
}

check_game
if [ "$view" = road ]; then
    final_turn=${BOTW_ROAD_TURN_SECONDS:-0.47}
    case "$final_turn" in
        0.47|0.37) ;;
        *) echo "Choose a road turn of 0.47 or 0.37 seconds" >&2; exit 2 ;;
    esac
    turn 6 1.35 turn
    turn 9 1.17 turn2
    turn 3 "$final_turn" turn3
    sleep 9
else
    sleep 10
    bash "$H/shot.sh" "$label-check10" 0.2 >/dev/null
    sleep 5
fi
for r in 1 2; do
    check_game
    bash "$H/bench_botw_plateau.sh" "$label-r$r"
done
if [ -n "${BOTW_HUD_PYTHON:-}" ]; then
    "$BOTW_HUD_PYTHON" -I "$H/botw_kakariko_hud.py" "$root/shots/$label"-r{1,2}-{pre,end}.png
fi
