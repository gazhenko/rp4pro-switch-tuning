#!/bin/bash
# Grand Prix and staff ghost menu navigation. H is the harness path and L the screenshot prefix.
press_shoulders() {
  # shellcheck disable=SC2016  # The device shell expands $value.
  adb shell 'for value in 1 0; do
    sendevent /dev/input/event3 1 310 "$value"
    sendevent /dev/input/event3 1 311 "$value"
    sendevent /dev/input/event3 0 0 0
    [ "$value" = 0 ] || sleep 0.3
  done'
}

menu_row() {
  adb exec-out screencap | python3 -I "$H/menu_row.py" "$@" 2>/dev/null
}

select_row() {
  local target=$1 current attempt
  shift
  # Course selection can still be fading in after six checks. Leave time
  # for the cursor to settle and verify the final move before giving up.
  for attempt in {1..12}; do
    current=$(menu_row "$@")
    [ "$current" = "$target" ] && return 0
    [ "$attempt" -eq 12 ] && break
    if [ "$current" -gt "$target" ] 2>/dev/null; then
      bash "$H/pad.sh" up
    elif [ "$current" -ge 0 ] 2>/dev/null; then
      bash "$H/pad.sh" down
    fi
    sleep 0.8
  done
  bash "$H/shot.sh" "$L-fail-row$target" 0.1 >&2
  echo "MK8D: menu row $target not reached" >&2
  return 1
}

mk8d_menu() {  # 0 Grand Prix, 1 Time Trials
  local seen=0
  adb shell input keyevent KEYCODE_WAKEUP
  adb shell wm dismiss-keyguard
  bash "$H/title.sh" "$L" "Mario Kart 8 Deluxe [0100152000022000][v0].nsp" "${BOOT_S:-60}" >/dev/null || return 2
  # Sample above the text. Require two detections to rule out title fireworks.
  for _ in {1..40}; do
    if [ "$(menu_row 190 75 146 216 287)" -ge 0 ] 2>/dev/null; then
      seen=$((seen + 1))
      [ "$seen" -ge 2 ] && break
      sleep 1
    else
      seen=0
      press_shoulders
      sleep 5
    fi
  done
  [ "$seen" -ge 2 ] || { echo "MK8D: main menu not reached" >&2; return 2; }
  select_row 0 190 75 146 216 287 || return 2  # Single Player
  bash "$H/pad.sh" a 0.2
  sleep 5
  # An A press during the title transition can be lost. Retry only if we
  # still see Single Player and have no highlight in the mode selector.
  if [ "$(menu_row 310 107 173 238 303)" = -1 ] && [ "$(menu_row 190 75 146 216 287)" = 0 ]; then
    bash "$H/pad.sh" a 0.2
    sleep 5
  fi
  select_row "$1" 310 107 173 238 303
}

# Pipe failures used to print an empty window and leave the caller thinking it succeeded.
measure_window() {
  local report
  report=$(python3 -I "$H/bench.py" "$L-r$1" "$S") || return 1
  echo "$report" | grep -oE '"(fps_avg|ft_ms_p50|ft_ms_p99|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' '
  echo " [r$1]"
}
