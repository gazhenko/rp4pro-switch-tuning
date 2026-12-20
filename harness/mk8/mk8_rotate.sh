#!/bin/bash
# mk8_rotate.sh OUTDIR FROM TO N : after a cup ends, steer from the class screen into cup TO (cursor rests on FROM).
# The autopilot must be paused (OUTDIR/PAUSE). Presses A every 3 s until the class menu shows 150cc highlighted,
# then character, kart, the D-pad moves and the Start Grand Prix prompt; returns once race 1 of the cup is on.
K="$(cd "$(dirname "$0")" && pwd)"; OUT=$1; FROM=$2; TO=$3; N=$4; IN=$K/../mpr/in.sh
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
"$IN" p:a:0.2; sleep 4; "$IN" p:a:0.2; sleep 3
"$IN" p:a:0.2; sleep 2; "$IN" p:a:0.2; sleep 2; "$IN" p:a:0.2; sleep 4
shot "rotate$N-grid"
dc=$(( TO % 6 - FROM % 6 )); dr=$(( TO / 6 - FROM / 6 )); toks=()
while [ $dc -gt 0 ]; do toks+=(hat:1:0 w:0.15 hat:0:0 w:0.45); dc=$((dc - 1)); done
while [ $dc -lt 0 ]; do toks+=(hat:-1:0 w:0.15 hat:0:0 w:0.45); dc=$((dc + 1)); done
while [ $dr -gt 0 ]; do toks+=(hat:0:1 w:0.15 hat:0:0 w:0.45); dr=$((dr - 1)); done
while [ $dr -lt 0 ]; do toks+=(hat:0:-1 w:0.15 hat:0:0 w:0.45); dr=$((dr + 1)); done
[ ${#toks[@]} -gt 0 ] && "$IN" "${toks[@]}"; sleep 1
"$IN" p:a:0.2; sleep 3
hud prompt || { shot "rotate$N-fail-prompt"; echo "rotate: prompt not found" >&2; exit 3; }
shot "rotate$N-prompt"
"$IN" p:a:0.2; sleep 8
for _ in $(seq 1 45); do hud race && exit 0; sleep 1; done
shot "rotate$N-fail-race"; exit 3
