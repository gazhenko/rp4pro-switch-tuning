#!/bin/bash
# pick_cup.sh OUTDIR CUP PREFIX : from the character screen (right after the class was chosen), reach the cup grid,
# put the cursor on CUP (0-11, reading order of the 6x2 grid), start it and wait for race 1's HUD. Returns 0 once
# the race shows, 3 if a screen is not found. Saves PREFIX"grid.png" and PREFIX"prompt.png" in OUTDIR.
# A is pressed only while the cup grid is not on screen, so a new-part notice on the kart screen costs one more
# press instead of sending a fixed press sequence (and the cup) astray. The cursor is read from the grid
# (cup_grid.py), not assumed, and checked before the cup is started.
K="$(cd "$(dirname "$0")" && pwd)"; OUT=${1:?outdir}; TO=${2:?cup}; P=${3:-}; IN=$K/../mpr/in.sh
. "$K/adb_deadline.sh"
grid() { adb exec-out screencap | python3 -I "$K/cup_grid.py" 2>/dev/null || echo -1; }
# The grid with no clear cursor (-2): read again, then nudge the cursor right and back, but never press A there.
settle() { local p; for i in $(seq 1 12); do p=$(grid); [ "$p" != -2 ] && break; sleep 0.7
  [ "$i" = 8 ] && "$IN" hat:1:0 w:0.15 hat:0:0 w:0.45 hat:-1:0 w:0.15 hat:0:0 w:0.45; done; echo "$p"; }
hud() { adb exec-out screencap | python3 -I "$K/../mk8d_hud.py" "$1"; }
shot() { adb exec-out screencap -p > "$OUT/$1.png"; sips -Z 800 "$OUT/$1.png" >/dev/null; }
pos=-1
for _ in $(seq 1 14); do      # character, body, tires, glider and any notice: one A per screen
  pos=$(grid); [ "$pos" = -2 ] && pos=$(settle); [ "$pos" -ge 0 ] && break
  [ "$pos" = -2 ] && break                              # the grid, but no cursor even after a nudge
  sleep 1.5; pos=$(grid); [ "$pos" = -2 ] && pos=$(settle); [ "$pos" -ge 0 ] && break   # a screen still fading in
  [ "$pos" = -2 ] && break
  "$IN" p:a:0.2; sleep 2.5
done
[ "$pos" -ge 0 ] || { shot "${P}fail-grid"; echo "pick_cup: cup grid not found" >&2; exit 3; }
shot "${P}grid"
for _ in 1 2 3; do
  dc=$(( TO % 6 - pos % 6 )); dr=$(( TO / 6 - pos / 6 )); toks=()
  while [ $dc -gt 0 ]; do toks+=(hat:1:0 w:0.15 hat:0:0 w:0.45); dc=$((dc - 1)); done
  while [ $dc -lt 0 ]; do toks+=(hat:-1:0 w:0.15 hat:0:0 w:0.45); dc=$((dc + 1)); done
  while [ $dr -gt 0 ]; do toks+=(hat:0:1 w:0.15 hat:0:0 w:0.45); dr=$((dr - 1)); done
  while [ $dr -lt 0 ]; do toks+=(hat:0:-1 w:0.15 hat:0:0 w:0.45); dr=$((dr + 1)); done
  [ ${#toks[@]} -gt 0 ] && "$IN" "${toks[@]}"; sleep 1
  pos=$(grid); [ "$pos" = -2 ] && pos=$(settle); [ "$pos" = "$TO" ] && break
  [ "$pos" -ge 0 ] || { sleep 1; pos=$(grid); [ "$pos" = -2 ] && pos=$(settle); }
  [ "$pos" -ge 0 ] || { shot "${P}fail-cursor"; echo "pick_cup: lost the cup grid" >&2; exit 3; }
done
[ "$pos" = "$TO" ] || { shot "${P}fail-cursor"; echo "pick_cup: cursor on cup $pos, not $TO" >&2; exit 3; }
"$IN" p:a:0.2; sleep 3
hud prompt || { shot "${P}fail-prompt"; echo "pick_cup: Start Grand Prix prompt not found" >&2; exit 3; }
shot "${P}prompt"
"$IN" p:a:0.2; sleep 8
for _ in $(seq 1 45); do hud race && exit 0; sleep 1; done
shot "${P}fail-race"; echo "pick_cup: race HUD not found" >&2; exit 3
