#!/bin/bash
# run_mk8d_ghost.sh <label>: Mario Kart 8 Deluxe staff-ghost replay (Time Trials -> Mario Kart Stadium -> View Ghost,
# "Nin*Chris" 1:53.191). A replay plays the same way every run (no AI, no input), unlike the Grand Prix bench.
# Menu rows are checked by colour (harness/menu_row.py), since MK8D remembers menu positions. Benches N (default 3)
# windows of SECS (default 30) s, starting ~14 s after "Start Replay?". EDEN_PKG selects the app.
H=$(cd "$(dirname "$0")" && pwd)
L=${1:?supply a benchmark label}
S=${SECS:-30}
N=${N:-3}
P=${EDEN_PKG:-dev.eden.eden_emulator}
# shellcheck source=mk8d_menu.sh
source "$H/mk8d_menu.sh"
trap 'adb shell am force-stop "$P"' EXIT
mk8d_menu 1 || exit 2
# Time Trials, character, body, tyres, glider, cup and course.
for _ in {1..7}; do bash "$H/pad.sh" a 0.2; sleep 4; done
# Read the blank right end of the highlighted row. Text on the left can
# mask enough yellow to miss the cursor while the menu animates.
select_row 2 307 92 155 216 279 341 || exit 2  # View Ghost
for _ in 1 2; do bash "$H/pad.sh" a 0.2; sleep 3; done  # staff ghost, Start Replay
bash "$H/pad.sh" a 0.2
sleep 14
bash "$H/shot.sh" "$L-start" >/dev/null
bash "$H/ingame.sh" || exit 2
if ! adb exec-out screencap | python3 -I "$H/mk8d_hud.py" race; then
  echo "MK8D: no coin and lap counters in the replay" >&2
  exit 2
fi
for r in $(seq 1 "$N"); do
  measure_window "$r" || exit 2
  bash "$H/shot.sh" "$L-r$r" >/dev/null
done
