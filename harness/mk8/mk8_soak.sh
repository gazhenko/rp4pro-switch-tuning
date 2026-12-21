#!/bin/bash
# mk8_soak.sh LABEL : MINUTES (60) of 150cc Grand Prix, rotating through CUPS ("3 9 10 11": Special, Lightning,
# Triforce, Bell) with record_soak.py capturing every frame. autopilot2.sh drives (Smart Steering holds the line),
# scenelog.py marks each race, mk8_rotate.sh picks the next cup after every fourth race.
#   [DRIVER_ZIP=Mesa-...zip] [EXTRA_INI=...] [CUPS="3 9 10 11"] [MINUTES=60] [MINAP=0] bash mk8_soak.sh LABEL
# Safety: device lock, no debug props, owner save verified before and restored after, per-game ini restored.
set -uo pipefail
K="$(cd "$(dirname "$0")" && pwd)"; H="$(cd "$K/.." && pwd)"
. "$K/adb_deadline.sh"
export EDEN_PKG=dev.eden.eden_emulator.rp4 DEVLOCK_OWNER=switch-tuning
TID=0100152000022000; PKG=$EDEN_PKG
DEV_INI=/sdcard/Android/data/$PKG/files/config/custom/$TID.ini
DRV_DIR=/storage/emulated/0/Android/data/$PKG/files/gpu_drivers
LABEL=${1:?label}; MINUTES=${MINUTES:-60}; MINAP=${MINAP:-0}; read -r -a CUPS <<<"${CUPS:-3 9 10 11}"
declare -A NAME=([0]=Mushroom [1]=Flower [2]=Star [3]=Special [4]=Egg [5]=Crossing [6]=Shell [7]=Banana [8]=Leaf [9]=Lightning [10]=Triforce [11]=Bell)
OUT=${MK8_OUT:-$K/../../results/rec/mk8}/soak-$LABEL; mkdir -p "$OUT/milestones"; rm -f "$OUT/STOP" "$OUT/PAUSE" "$OUT/races"
temps() { adb shell 'for z in /sys/class/thermal/thermal_zone*; do t=$(cat $z/type); case $t in mtktsAP) a=$(cat $z/temp);; mtktscpu) c=$(cat $z/temp);; esac; done; echo $a $c' | tr -d '\r'; }
mark() { printf '{"wall": %s, "event": "%s", "note": "%s"}\n' "$(date +%s.%N | cut -c1-14)" "$1" "$2" >> "$OUT/cups.jsonl"; }
snap() { adb exec-out screencap -p > "$OUT/milestones/$1.png"; sips -Z 800 "$OUT/milestones/$1.png" >/dev/null; }
REC=; AP=; SL=; ERR=0
cleanup() {
  set +e
  touch "$OUT/STOP"; [ -n "$AP" ] && kill "$AP" 2>/dev/null; "$K/../mpr/in.sh" u:a u:l >/dev/null 2>&1
  [ -n "$REC" ] && { kill -TERM "$REC" 2>/dev/null; for _ in $(seq 1 30); do kill -0 "$REC" 2>/dev/null || break; sleep 1; done; }
  [ -n "$SL" ] && wait "$SL" 2>/dev/null
  adb logcat -d | grep -iE 'MESA|panvk|kbase|fault|DEVICE_LOST|Fatal|SIGSEGV|tombstone' | tail -n 120 > "$OUT/logcat_key.txt"
  adb shell "tail -n 60 /sdcard/Android/data/$PKG/files/log/eden_log.txt" > "$OUT/eden_log_tail.txt" 2>/dev/null
  adb shell am force-stop $PKG
  [ -f "$OUT/promoted_ini.bak" ] && { adb push "$OUT/promoted_ini.bak" "$DEV_INI" >/dev/null; adb shell chmod 664 "$DEV_INI"; }
  bash "$K/mk8_save.sh" restore
  [ "${KEEP_LOCK:-0}" = 1 ] || { adb shell svc power stayon false; bash "$H/devlock.sh" release; }
}
trap cleanup EXIT
bash "$H/devlock.sh" take "mk8-soak-$LABEL"
adb shell am force-stop dev.eden.eden_emulator $PKG
bad=$(adb shell 'getprop | grep -E "debug\.(eden|mesa)" | grep -v "\[\]$" || true' | tr -d '\r')
[ -z "$bad" ] || { echo "debug props set: $bad" >&2; exit 2; }
bash "$K/mk8_save.sh" verify || exit 2
adb pull "$DEV_INI" "$OUT/promoted_ini.bak" >/dev/null
[ -n "${DRIVER_ZIP:-}" ] && python3 -I "$H/pgcfg.py" $TID "GpuDriver.driver_path=$DRV_DIR/$DRIVER_ZIP"
# shellcheck disable=SC2086
[ -n "${EXTRA_INI:-}" ] && python3 -I "$H/pgcfg.py" $TID $EXTRA_INI
drv=$(adb shell "grep -E '^driver_path=' $DEV_INI" | tr -d '\r'); [ -n "$drv" ] || drv="global: $(adb shell "grep -E '^driver_path=' /sdcard/Android/data/$PKG/files/config/config.ini" | tr -d '\r')"
{ echo "label=$LABEL driver=$drv extra_ini=${EXTRA_INI:-} cups=${CUPS[*]} minutes=$MINUTES"; date; } > "$OUT/config.txt"; cat "$OUT/config.txt"
adb shell svc power stayon usb
if [ "$MINAP" -gt 0 ]; then
  while read -r a c <<<"$(temps)"; [ "${a:-0}" -gt "$MINAP" ]; do echo "[cool] AP=$a CPU=$c"; sleep 30; done
fi
echo "[launch] AP/CPU $(temps)" | tee -a "$OUT/config.txt"
adb logcat -c
CUP=${CUPS[0]} bash "$K/mk8_nav.sh" "$OUT" || exit 3
python3 -I "$K/../mpr/record_soak.py" --duration $((MINUTES * 60)) --outdir "$OUT" > "$OUT/rec.log" 2>&1 & REC=$!
mark cup "${NAME[${CUPS[0]}]} Cup"
python3 -I "$K/scenelog.py" "$OUT" 4 > "$OUT/scenelog.log" 2>&1 & SL=$!
ITEM_EVERY=3 "$K/autopilot2.sh" "$OUT" $((MINUTES * 60 + 120)) 5 > "$OUT/ap.log" 2>&1 & AP=$!
t0=$(date +%s); ci=0; rot=0; next_snap=0
snap min_00
while kill -0 $REC 2>/dev/null; do
  sleep 3
  kill -0 $AP 2>/dev/null || { echo "[error] autopilot ended: $(cat "$OUT/ap.log")"; ERR=1; mark error "autopilot ended"; break; }
  el=$(( $(date +%s) - t0 ))
  n=$(cat "$OUT/races" 2>/dev/null || echo 0)
  if [ "$n" -ge $(( 4 * (rot + 1) )) ]; then
    rot=$((rot + 1)); from=${CUPS[$ci]}; ci=$(( (ci + 1) % ${#CUPS[@]} )); to=${CUPS[$ci]}
    touch "$OUT/PAUSE"; mark rotate "to ${NAME[$to]} Cup"
    bash "$K/mk8_rotate.sh" "$OUT" "$from" "$to" "$rot" >> "$OUT/rotate.log" 2>&1; rc=$?
    case $rc in
      0) mark cup "${NAME[$to]} Cup" ;;
      4) ci=$(( (ci - 1 + ${#CUPS[@]}) % ${#CUPS[@]} )); mark cup "${NAME[$from]} Cup (repeat)" ;;
      *) mark cup "unknown (rotation failed rc=$rc)" ;;
    esac
    rm -f "$OUT/PAUSE"
    echo "[t+${el}s] rotation $rot rc=$rc -> ${NAME[${CUPS[$ci]}]} AP/CPU $(temps)"
  fi
  if [ "$el" -ge $(( (next_snap + 1) * 240 )) ] && [ ! -e "$OUT/PAUSE" ]; then
    next_snap=$((next_snap + 1)); snap "min_$(printf %02d $((next_snap * 4)))"; mark snap "min_$((next_snap * 4))"
    echo "[t+${el}s] races=$n AP/CPU $(temps)"
  fi
done
wait $REC 2>/dev/null; REC=
snap final
echo "[end] races=$(cat "$OUT/races" 2>/dev/null) err=$ERR AP/CPU $(temps)" | tee -a "$OUT/config.txt"
