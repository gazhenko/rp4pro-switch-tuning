#!/bin/bash
# autopilot2.sh OUTDIR SECS [EVERY] : hold A; release and re-press it every EVERY s (5) so menus see a press; tap L
# (use item) every ITEM_EVERY (3) cycles. While OUTDIR/PAUSE exists it lets go of every button and waits.
# When OUTDIR/STUCK appears (scenelog.py), it reverses out with B and a full turn, alternating sides.
# Stops early if Eden's pid changes (exit 9) or OUTDIR/STOP appears.
K="$(cd "$(dirname "$0")" && pwd)"; OUT=${1:?outdir}; END=$(( $(date +%s) + ${2:?secs} )); E=${3:-5}
. "$K/adb_deadline.sh"
PKG=${EDEN_PKG:-dev.eden.eden_emulator.rp4}; IE=${ITEM_EVERY:-3}
pid0=$(adb shell pidof $PKG | tr -d '\r'); [ -n "$pid0" ] || exit 9; n=0; held=0
while [ "$(date +%s)" -lt "$END" ] && [ ! -e "$OUT/STOP" ]; do
  if [ -e "$OUT/PAUSE" ]; then [ $held = 1 ] && { "$K/../mpr/in.sh" u:a u:l; held=0; }; sleep 1; continue; fi
  p=$(adb shell pidof $PKG | tr -d '\r'); [ "$p" = "$pid0" ] || { echo "autopilot: eden pid changed ($pid0 -> $p)" >&2; "$K/../mpr/in.sh" u:a; exit 9; }
  if [ -e "$OUT/STUCK" ]; then   # scenelog.py saw a frozen view: back out with B, alternating the turn, then go on
    s=$(( ${s:-0} + 1 )); x=$(( s % 2 ? -32767 : 32767 ))
    "$K/../mpr/in.sh" u:a u:l d:b ls:$x:0 w:2.0 u:b ls:$((-x)):0 d:a w:1.2; held=1; rm -f "$OUT/STUCK"
    echo "$(date +%s) backed out (turn $x)" >> "$OUT/stuck.log"
  fi
  n=$((n + 1))
  if [ $held = 0 ]; then "$K/../mpr/in.sh" d:a; held=1
  elif [ $((n % IE)) = 0 ]; then "$K/../mpr/in.sh" u:a w:0.08 d:a d:l w:0.12 u:l
  else "$K/../mpr/in.sh" u:a w:0.08 d:a; fi
  sleep "$E"
done
"$K/../mpr/in.sh" u:a u:l
