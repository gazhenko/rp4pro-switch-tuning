#!/bin/bash
# run_mk8d_race.sh <label>: Mushroom Cup, race 1. Measure N (3) windows of SECS (30)
# seconds after the coin and lap counters appear and the countdown finishes.
H=$(cd "$(dirname "$0")" && pwd)
L=${1:?supply a benchmark label}
S=${SECS:-30}
N=${N:-3}
P=${EDEN_PKG:-dev.eden.eden_emulator}
# shellcheck source=mk8d_menu.sh
source "$H/mk8d_menu.sh"
trap 'adb shell am force-stop "$P"' EXIT
scene() { adb exec-out screencap | python3 -I "$H/mk8d_hud.py" "$1"; }
fail() {
  bash "$H/shot.sh" "$L-failed" 0.1 >&2
  echo "MK8D: $*" >&2
  exit 2
}

mk8d_menu 0 || exit 2
# Confirm GP, class, character, kart parts and cup. Stop at the prompt even if
# a menu remembered a different selection or a loading screen took longer.
for i in {1..10}; do
  scene prompt && break
  bash "$H/pad.sh" a 0.2
  sleep 3
done
scene prompt || fail "Start Grand Prix prompt not found"
bash "$H/shot.sh" "$L-start" 0.1 >/dev/null
bash "$H/pad.sh" a 0.2
if [ -n "$INTRO" ]; then
  for i in {1..6}; do sleep 3; bash "$H/shot.sh" "$L-intro$i" >/dev/null; done
  bash "$H/ingame.sh"
  exit $?
fi

# The flyover duration varies. Check for the racing HUD and allow the lights to turn green.
sleep 10
for i in {1..35}; do
  scene race && break
  sleep 1
done
scene race || fail "race counters not found"
bash "$H/pad.sh" a 5
scene race || fail "lost the race during countdown"
bash "$H/shot.sh" "$L-driving" 0.1 >/dev/null

# The default Smart Steering keeps the kart on track. Scripted swerves
# sometimes pushed the camera through a barrier near the end of lap 1.
for r in $(seq 1 "$N"); do
  bash "$H/ingame.sh" || exit 2
  bash "$H/pad.sh" a "$((S + 6))" &
  sleep 2
  if [ -n "$PROF" ]; then
    (sleep "$((S / 2))"; adb shell "top -H -b -n 1 -d 2 -p \$(pidof $P)" | head -25 > "$H/../results/$L-r$r-top.txt") &
  fi
  if ! measure_window "$r"; then
    wait
    fail "window $r was incomplete"
  fi
  wait
  scene race || fail "race counters missing after window $r"
  if [ "$r" = "$N" ]; then suffix=end; else suffix=r$r; fi
  bash "$H/shot.sh" "$L-$suffix" 0.1 >/dev/null
done
