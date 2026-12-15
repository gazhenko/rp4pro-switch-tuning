#!/usr/bin/env bash
# Load the Frigate landing pad in first person with 99 energy. Confirm the
# location visually first. Reserve the device and start a thermal monitor.
# Usage: PYTHON=/path/to/python-with-pillow bash harness/bench_mpr_pad.sh LABEL OUTPUT_DIRECTORY
# Use a new output directory. Keep raw timing dumps private.
set -euo pipefail
umask 077
H=$(cd "$(dirname "$0")" && pwd)
L=${1:?supply a new label}
out=${2:?supply a new output directory}
python=${PYTHON:-python3}
export EDEN_PKG=${EDEN_PKG:-dev.eden.eden_emulator.rp4}
case "$L" in *[!a-zA-Z0-9_-]*|'') echo 'Invalid label' >&2; exit 2;; esac
case "$EDEN_PKG" in dev.eden.eden_emulator.rp4|dev.eden.eden_emulator) ;; *) exit 2;; esac
mkdir "$out"
pid=$(adb shell pidof "$EDEN_PKG")
test -n "$pid"
lock=$(adb shell cat /data/local/tmp/bench.lock)
test -n "$lock"
check() {
    if [[ -n ${MPR_GUARD_LOG:-} && -s "$MPR_GUARD_LOG" ]]; then
        echo 'Monitor interrupted the test. Discard this run.' >&2
        exit 3
    fi
    test "$(adb shell cat /data/local/tmp/bench.lock)" = "$lock"
    test "$(adb shell pidof "$EDEN_PKG")" = "$pid"
    adb shell 'dumpsys activity activities | grep topResumedActivity' |
        grep -F "$EDEN_PKG/" | grep -F EmulationActivity >/dev/null
}
capture() {
    check
    adb exec-out screencap -p > "$out/$1.png"
    sips -Z 800 "$out/$1.png" >/dev/null
    "$python" -I "$H/mpr_frigate_hud.py" "$2" "$out/$1.png"
}
toggle() {
    check
    bash "$H/pad.sh" y 0.2
    sleep 2
}
move() {
    # The original run_mpr_ball.sh route. Run the whole pattern between
    # windows so the next view starts at the same point in the input loop.
    for _ in 1 2 3 4; do
        check
        bash "$H/pad.sh" stick 0 -32767 2
        bash "$H/pad.sh" stick 32767 0 1.5
        bash "$H/pad.sh" stick 0 32767 2
        bash "$H/pad.sh" stick -32767 0 1.5
    done
}
record() {
    capture "$1-pre" "$2"
    move &
    mover=$!
    RP4_SF_CAPTURE="$out/$1-sf.txt" python3 -I "$H/bench.py" "$L-$1" 20 "$out" > "$out/$1-score" ||
        { wait "$mover" || true; exit 1; }
    wait "$mover"
    capture "$1-end" "$2"
    head -1 "$out/$1-score"
}

check
adb shell "grep 'Load: Loading .* (0100' /sdcard/Android/data/$EDEN_PKG/files/log/eden_log.txt | tail -1" |
    grep -iq 010012101468C000 || { echo 'Metroid Prime Remastered required' >&2; exit 2; }
capture pad visor
toggle
capture morphed ball
move
for trial in 1 2 3; do
    record "ball$trial" ball
    toggle
    if [[ "$trial" != 3 ]]; then toggle; fi
done
record fp visor

