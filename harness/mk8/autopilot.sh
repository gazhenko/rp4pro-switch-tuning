#!/bin/bash
# autopilot.sh SECS [EVERY] : hold A; release and re-press it every EVERY s (5) so menus see a press.
# Optional ITEM_EVERY=N: also tap L (use item) every N cycles. Stops early if Eden's pid changes.
K="$(cd "$(dirname "$0")" && pwd)"; END=$(( $(date +%s) + ${1:?secs} )); E=${2:-5}; PKG=${EDEN_PKG:-dev.eden.eden_emulator.rp4}
pid0=$(adb shell pidof $PKG | tr -d '\r'); [ -n "$pid0" ] || exit 9; n=0
"$K/../mpr/in.sh" d:a
while [ "$(date +%s)" -lt "$END" ]; do
  sleep "$E"; n=$((n+1))
  p=$(adb shell pidof $PKG | tr -d '\r'); [ "$p" = "$pid0" ] || { echo "autopilot: eden pid changed ($pid0 -> $p)" >&2; "$K/../mpr/in.sh" u:a; exit 9; }
  if [ -n "$ITEM_EVERY" ] && [ $((n % ITEM_EVERY)) = 0 ]; then "$K/../mpr/in.sh" u:a w:0.08 d:a d:l w:0.12 u:l; else "$K/../mpr/in.sh" u:a w:0.08 d:a; fi
done
"$K/../mpr/in.sh" u:a
