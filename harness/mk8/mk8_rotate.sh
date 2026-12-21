#!/bin/bash
# mk8_rotate.sh OUTDIR FROM TO N : after a cup ends, steer from the class screen into cup TO. FROM is kept for
# the logs: the cursor is read from the grid. The autopilot must be paused (OUTDIR/PAUSE). Presses A every 3 s
# until the class menu shows 150cc highlighted, then pick_cup.sh goes through character and kart (and any
# new-part notice) to the grid and starts the cup; returns once race 1 of the cup is on.
K="$(cd "$(dirname "$0")" && pwd)"; OUT=$1; FROM=$2; TO=$3; N=$4; IN=$K/../mpr/in.sh
. "$K/adb_deadline.sh"
row() { adb exec-out screencap | python3 -I "$K/../menu_row.py" "$@" 2>/dev/null; }
hud() { adb exec-out screencap | python3 -I "$K/../mk8d_hud.py" "$1"; }
shot() { adb exec-out screencap -p > "$OUT/$1.png"; sips -Z 800 "$OUT/$1.png" >/dev/null; }
ok=0
for _ in $(seq 1 40); do
  [ "$(row 260 75 146 212 277 343)" = 2 ] && { ok=1; break; }
  hud race && { echo "rotate: a race started on its own" >&2; shot "rotate$N-race"; exit 4; }
  "$IN" p:a:0.15; sleep 3
done
[ $ok = 1 ] || { shot "rotate$N-fail-class"; echo "rotate: class menu not found" >&2; exit 3; }
"$IN" p:a:0.2; sleep 4                            # class -> character
exec bash "$K/pick_cup.sh" "$OUT" "$TO" "rotate$N-"
