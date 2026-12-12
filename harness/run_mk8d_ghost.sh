#!/bin/bash
# run_mk8d_ghost.sh <label>: Mario Kart 8 Deluxe staff-ghost replay (Time Trials -> Mario Kart Stadium -> View Ghost,
# "Nin*Chris" 1:53.191). A replay plays the same way every run (no AI, no input), unlike the Grand Prix bench.
# Menu rows are checked by colour (harness/menu_row.py), since MK8D remembers menu positions. Benches N (default 3)
# windows of SECS (default 30) s, starting ~14 s after "Start Replay?". EDEN_PKG selects the app.
H=$(cd "$(dirname "$0")" && pwd); adb shell input keyevent KEYCODE_WAKEUP; adb shell wm dismiss-keyguard; L=$1; S=${SECS:-30}; N=${N:-3}
LR() { adb shell "sendevent /dev/input/event3 1 310 1; sendevent /dev/input/event3 1 311 1; sendevent /dev/input/event3 0 0 0; sleep 0.3; sendevent /dev/input/event3 1 310 0; sendevent /dev/input/event3 1 311 0; sendevent /dev/input/event3 0 0 0"; }
row() { adb exec-out screencap | python3 -I $H/menu_row.py "$@" 2>/dev/null; }
pick() {  # pick <target> <x> <rows...>: move the cursor to row <target>
  local t=$1; shift
  for k in 1 2 3 4 5 6; do
    local r=$(row "$@"); [ "$r" = "$t" ] && return 0
    if [ "$r" -ge 0 ] 2>/dev/null && [ "$r" -gt "$t" ]; then bash $H/pad.sh up; else bash $H/pad.sh down; fi; sleep 0.8
  done
  bash $H/shot.sh $L-fail-row$t 0.1 >/dev/null; echo "run_mk8d_ghost: menu row $t not reached (shots/$L-fail-row$t.png)" >&2; return 1
}
bash $H/title.sh $L "Mario Kart 8 Deluxe [0100152000022000][v0].nsp" ${BOOT_S:-60} >/dev/null
# Boot time varies (Eden builds ~2700 cached shaders first), so press L+R until the main menu shows up.
seen=0; for k in $(seq 1 40); do   # two detections in a row, so a stray frame on the title can't pass
  if [ "$(row 200 86 157 227 298)" -ge 0 ] 2>/dev/null; then seen=$((seen+1)); [ $seen -ge 2 ] && break; sleep 1; continue; fi
  seen=0; LR; sleep 5; done
[ $seen -ge 2 ] || { echo "run_mk8d_ghost: main menu not reached" >&2; adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}; exit 2; }
pick 0 200 86 157 227 298 || { adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}; exit 2; }   # Single Player
bash $H/pad.sh a 0.2; sleep 5
pick 1 220 107 173 238 303 || { adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}; exit 2; }   # Time Trials
bash $H/pad.sh a 0.2; sleep 4
for i in 1 2 3 4 5 6; do bash $H/pad.sh a 0.2; sleep 4; done              # character, body, tyres, glider, cup, course
pick 2 220 92 155 216 279 341 || { adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}; exit 2; } # View Ghost
bash $H/pad.sh a 0.2; sleep 3; bash $H/pad.sh a 0.2; sleep 3                # staff ghost, "Start Replay?" OK
bash $H/pad.sh a 0.2; sleep 14
bash $H/shot.sh $L-start >/dev/null
bash $H/ingame.sh || exit 2
for r in $(seq 1 $N); do
  python3 -I $H/bench.py $L-r$r $S 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '; echo " [r$r]"
  bash $H/shot.sh $L-r$r >/dev/null
done
adb shell am force-stop ${EDEN_PKG:-dev.eden.eden_emulator}
