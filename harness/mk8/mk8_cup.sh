#!/bin/bash
# mk8_cup.sh LABEL : one 150cc Grand Prix (CUP, default 3 = Special Cup) driven by autopilot.sh with SurfaceFlinger
# recorded the whole time and each race marked by scenelog.py. Stops after RACES (4) races or MAXMIN (25) minutes.
#   [DRIVER_ZIP=Mesa-...zip] [EXTRA_INI="Section.key=v ..."] [CUP=3] [CC_ROW=2] [MINAP=0] bash mk8_cup.sh LABEL
# MINAP (millidegrees) waits for the AP sensor to cool below it before launching, so runs start alike.
# DIAG_PROPS="debug.x=v ..." sets diagnostic properties (a profiler, say) after the no-props check; the
# cleanup clears them again and checks. Runs with them are diagnostics, not benchmarks.
# Safety: device lock, no debug props left, owner save verified before and restored after, per-game ini restored.
set -uo pipefail
K="$(cd "$(dirname "$0")" && pwd)"; H="$(cd "$K/.." && pwd)"
. "$K/adb_deadline.sh"
export EDEN_PKG=dev.eden.eden_emulator.rp4 DEVLOCK_OWNER=switch-tuning
TID=0100152000022000; PKG=$EDEN_PKG
DEV_INI=/sdcard/Android/data/$PKG/files/config/custom/$TID.ini
DRV_DIR=/storage/emulated/0/Android/data/$PKG/files/gpu_drivers
LABEL=${1:?label}; RACES=${RACES:-4}; MAXMIN=${MAXMIN:-25}; MINAP=${MINAP:-0}
OUT=${MK8_OUT:-$K/../../results/rec/mk8}/cup-$LABEL; mkdir -p "$OUT"; rm -f "$OUT/STOP" "$OUT/races"
temps() { adb shell 'for z in /sys/class/thermal/thermal_zone*; do t=$(cat $z/type); case $t in mtktsAP) a=$(cat $z/temp);; mtktscpu) c=$(cat $z/temp);; esac; done; echo $a $c' | tr -d '\r'; }
REC=; AP=; SL=
cleanup() {
  set +e
  touch "$OUT/STOP"; [ -n "$AP" ] && kill "$AP" 2>/dev/null; "$K/../mpr/in.sh" u:a u:l >/dev/null 2>&1
  [ -n "$REC" ] && { kill -TERM "$REC" 2>/dev/null; for _ in $(seq 1 30); do kill -0 "$REC" 2>/dev/null || break; sleep 1; done; }
  [ -n "$SL" ] && wait "$SL" 2>/dev/null
  adb logcat -d | grep -iE 'MESA|panvk|kbase|fault|DEVICE_LOST|Fatal|SIGSEGV|tombstone' | tail -n 80 > "$OUT/logcat_key.txt"
  adb shell am force-stop $PKG
  for kv in ${DIAG_PROPS:-}; do adb shell setprop "${kv%%=*}" "''"; done
  left=$(adb shell 'getprop | grep -E "debug\.(eden|mesa)" | grep -v "\[\]$" || true' | tr -d '\r')
  [ -z "$left" ] || echo "WARNING: debug props still set: $left" >&2
  [ -f "$OUT/promoted_ini.bak" ] && { adb push "$OUT/promoted_ini.bak" "$DEV_INI" >/dev/null; adb shell chmod 664 "$DEV_INI"; }
  bash "$K/mk8_save.sh" restore
  [ "${KEEP_LOCK:-0}" = 1 ] || { adb shell svc power stayon false; bash "$H/devlock.sh" release; }
}
trap cleanup EXIT
bash "$H/devlock.sh" take "mk8-$LABEL"
adb shell am force-stop dev.eden.eden_emulator $PKG
bad=$(adb shell 'getprop | grep -E "debug\.(eden|mesa)" | grep -v "\[\]$" || true' | tr -d '\r')
[ -z "$bad" ] || { echo "debug props set: $bad" >&2; exit 2; }
bash "$K/mk8_save.sh" verify || exit 2
for kv in ${DIAG_PROPS:-}; do adb shell setprop "${kv%%=*}" "${kv#*=}"; echo "diag prop ${kv%%=*}=$(adb shell getprop "${kv%%=*}" | tr -d '\r')"; done
adb pull "$DEV_INI" "$OUT/promoted_ini.bak" >/dev/null
[ -n "${DRIVER_ZIP:-}" ] && python3 -I "$H/pgcfg.py" $TID "GpuDriver.driver_path=$DRV_DIR/$DRIVER_ZIP"
# shellcheck disable=SC2086
[ -n "${EXTRA_INI:-}" ] && python3 -I "$H/pgcfg.py" $TID $EXTRA_INI
drv=$(adb shell "grep -E '^driver_path=' $DEV_INI" | tr -d '\r'); [ -n "$drv" ] || drv="global: $(adb shell "grep -E '^driver_path=' /sdcard/Android/data/$PKG/files/config/config.ini" | tr -d '\r')"
{ echo "label=$LABEL driver=$drv extra_ini=${EXTRA_INI:-} cup=${CUP:-3} cc_row=${CC_ROW:-2} races=$RACES${DIAG_PROPS:+ diag_props=$DIAG_PROPS}"; date; } > "$OUT/config.txt"; cat "$OUT/config.txt"
adb shell svc power stayon usb
if [ "$MINAP" -gt 0 ]; then
  while read -r a c <<<"$(temps)"; [ "${a:-0}" -gt "$MINAP" ]; do echo "[cool] AP=$a CPU=$c"; sleep 30; done
fi
echo "[launch] AP/CPU $(temps)" | tee -a "$OUT/config.txt"
adb logcat -c
bash "$K/mk8_nav.sh" "$OUT" || exit 3
python3 -I "$K/../mpr/record_soak.py" --duration $((MAXMIN * 60)) --outdir "$OUT" > "$OUT/rec.log" 2>&1 & REC=$!
python3 -I "$K/scenelog.py" "$OUT" 4 > "$OUT/scenelog.log" 2>&1 & SL=$!
ITEM_EVERY=3 "$K/autopilot.sh" $((MAXMIN * 60)) 5 > "$OUT/ap.log" 2>&1 & AP=$!
end=$(( $(date +%s) + MAXMIN * 60 )); i=0
while [ "$(date +%s)" -lt "$end" ]; do
  sleep 15; i=$((i + 1))
  kill -0 $AP 2>/dev/null || { echo "[stop] autopilot ended: $(cat "$OUT/ap.log")"; break; }
  n=$(cat "$OUT/races" 2>/dev/null || echo 0)
  [ $((i % 8)) = 0 ] && { adb exec-out screencap -p > "$OUT/snap-$(printf %03d $i).png"; sips -Z 640 "$OUT/snap-$(printf %03d $i).png" >/dev/null; echo "[t+$((i*15))s] races=$n AP/CPU $(temps)"; }
  [ "$n" -ge "$RACES" ] && { sleep 3; echo "[stop] $n races done"; break; }
done
adb exec-out screencap -p > "$OUT/final.png"; sips -Z 640 "$OUT/final.png" >/dev/null
echo "[end] AP/CPU $(temps)" | tee -a "$OUT/config.txt"
