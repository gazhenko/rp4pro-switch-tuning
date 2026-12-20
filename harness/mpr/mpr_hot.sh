#!/usr/bin/env bash
# Metroid Prime Remastered pre-heated bench in Reactor Core Entrance (just outside the Frigate save station),
# loaded from the slot-2 bench save.
#
#   [DRIVER_ZIP=Mesa-...zip] [EXTRA_INI="Section.key=v ..."] [EXTRA_PROPS="k=v ..."] [CHEAT=1|0] \
#   [HEAT_AP=51000] [HEAT_MAX_S=900] [HOT_SECS=60] [COOL=0|1] bash mpr_hot.sh LABEL
#
# Runs: (optional cool ball + fp), heat by Morph Ball rolling until AP >= HEAT_AP, then hot Morph Ball roll and
# hot first-person strafe, HOT_SECS each, recorded by bench_hot.py.
# CHEAT=1 (default) loads an infinite-energy cheat (damage routine patch) so the room's turrets cannot kill Samus
# during long runs; it is removed on exit. Safety: device lock, no debug props, owner save.bin verified before and
# restored + verified after, promoted per-game ini restored, props cleared.
set -euo pipefail
W="$(cd "$(dirname "$0")" && pwd)"
REPO=${REPO:-$(cd "$W/../.." && pwd)}
H=$REPO/harness
export EDEN_PKG=dev.eden.eden_emulator.rp4 DEVLOCK_OWNER=switch-tuning
TID=010012101468C000
BID=67C9CA1428222752
ROM="Metroid Prime Remastered [010012101468C000][v0].nsp"
DEV_INI=/sdcard/Android/data/$EDEN_PKG/files/config/custom/$TID.ini
CHEAT_DIR=/sdcard/Android/data/$EDEN_PKG/files/load/$TID/rp4-bench-infhp
DRV_DIR=/storage/emulated/0/Android/data/$EDEN_PKG/files/gpu_drivers
LABEL=${1:?label}
HEAT_AP=${HEAT_AP:-51000}; HEAT_MAX_S=${HEAT_MAX_S:-900}; HOT_SECS=${HOT_SECS:-60}; COOL=${COOL:-0}; CHEAT=${CHEAT:-1}
SPOT=${SPOT:-rce}   # rce = Reactor Core Entrance (turrets); save = stay in the save station (no enemies; cheat on/off control)
DRIVER_ZIP=${DRIVER_ZIP:-}; EXTRA_INI=${EXTRA_INI:-}; EXTRA_PROPS=${EXTRA_PROPS:-}
OUT=$W/run-$LABEL; mkdir -p "$OUT"
IN=$W/in.sh

snap() { adb exec-out screencap -p > "$OUT/$1.png"; sips -Z 800 "$OUT/$1.png" >/dev/null; }
temps() {
    adb shell 'for z in /sys/class/thermal/thermal_zone*; do t=$(cat $z/type); case $t in mtktsAP) a=$(cat $z/temp);; mtktscpu) c=$(cat $z/temp);; esac; done; echo $a $c' | tr -d '\r'
}
ingame() { adb shell 'dumpsys activity activities | grep topResumedActivity' | grep -F "$EDEN_PKG/" | grep -q EmulationActivity; }
clear_props() { for kv in $EXTRA_PROPS; do adb shell setprop "${kv%%=*}" '""' >/dev/null 2>&1 || true; done; }
cleanup() {
    set +e
    adb shell am force-stop $EDEN_PKG >/dev/null 2>&1
    clear_props
    adb shell rm -rf "$CHEAT_DIR" >/dev/null 2>&1
    [ -f "$OUT/promoted_ini.bak" ] && { adb push "$OUT/promoted_ini.bak" "$DEV_INI" >/dev/null 2>&1; adb shell chmod 664 "$DEV_INI" >/dev/null 2>&1; }
    bash "$W/mpr_save.sh" restore-owner
    adb shell svc power stayon false >/dev/null 2>&1
    bash "$H/devlock.sh" release >/dev/null 2>&1
}
trap cleanup EXIT

bash "$H/devlock.sh" take "mpr-hot-$LABEL"
adb shell am force-stop dev.eden.eden_emulator $EDEN_PKG
bad=$(adb shell 'getprop | grep -E "debug\.(eden|mesa)" | grep -v "\[\]$" || true' | tr -d '\r')
[ -z "$bad" ] || { echo "debug props set: $bad" >&2; exit 2; }
bash "$W/mpr_save.sh" verify-owner
bash "$W/mpr_save.sh" push-bench
adb pull "$DEV_INI" "$OUT/promoted_ini.bak" >/dev/null
if [ -n "$DRIVER_ZIP" ]; then python3 -I "$H/pgcfg.py" $TID "GpuDriver.driver_path=$DRV_DIR/$DRIVER_ZIP"; fi
# shellcheck disable=SC2086
if [ -n "$EXTRA_INI" ]; then python3 -I "$H/pgcfg.py" $TID $EXTRA_INI; fi
for kv in $EXTRA_PROPS; do adb shell setprop "${kv%%=*}" "${kv#*=}"; done
if [ "$CHEAT" = 1 ]; then adb shell mkdir -p "$CHEAT_DIR/cheats"; adb push "$W/cheat-infhp.txt" "$CHEAT_DIR/cheats/$BID.txt" >/dev/null; fi
adb shell "grep -E '^driver_path=' $DEV_INI" | tee "$OUT/driver.txt"
{ echo "label=$LABEL driver_zip=${DRIVER_ZIP:-promoted} extra_ini=$EXTRA_INI extra_props=$EXTRA_PROPS cheat=$CHEAT spot=$SPOT"; date; } > "$OUT/config.txt"

adb logcat -c || true
adb shell svc power stayon usb; adb shell input keyevent WAKEUP; adb shell wm dismiss-keyguard >/dev/null 2>&1 || true
echo "[boot] AP/CPU $(temps)"
adb shell monkey -p $EDEN_PKG -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; sleep 10
bash "$H/launch.sh" "$ROM" >/dev/null
sleep 20
bash "$W/load_slot2.sh" "$OUT"
if [ "$SPOT" = save ]; then $IN p:y:0.15 w:1.5; else bash "$W/spot_rce.sh" enter; fi
snap in-room
echo "[ready] AP/CPU $(temps)"

record() {  # record NAME SPOT SECS
    local name=$1 spot=$2 secs=$3
    snap "$name-pre"
    bash "$W/spot_$spot.sh" loop "$((secs + 2))" &
    local mp=$!
    python3 -u "$W/bench_hot.py" "$LABEL-$name" "$secs" "$OUT" | tail -2
    wait $mp || true
    snap "$name-end"
}

if [ "$COOL" = 1 ]; then
    record cool-ball rce "$HOT_SECS"
    bash "$W/spot_rce.sh" leave
    record cool-fp rcefp "$HOT_SECS"
    $IN p:y:0.15 w:1.5
fi

t0=$(date +%s)
while :; do
    read -r ap cpu <<<"$(temps)"; el=$(( $(date +%s) - t0 ))
    echo "[heat ${el}s] AP=$ap CPU=$cpu"
    [ "${ap:-0}" -ge "$HEAT_AP" ] && break
    [ "$el" -ge "$HEAT_MAX_S" ] && { echo "[heat] max time reached"; break; }
    bash "$W/spot_heat.sh" loop 20
done
echo "heat_s=$(( $(date +%s) - t0 )) ap_cpu=$(temps)" | tee "$OUT/heat.txt"

record hot-ball rce "$HOT_SECS"
bash "$W/spot_rce.sh" leave
record hot-fp rcefp "$HOT_SECS"
ingame && snap final
adb logcat -d | grep -iE 'MESA|panvk|kbase|fault|DEVICE_LOST|Fatal|SIGSEGV' | tail -n 80 > "$OUT/logcat_key.txt" || true
adb shell "grep -iE 'cheat|rp4 present|vsync-pll|Loading .*0100121' /sdcard/Android/data/$EDEN_PKG/files/log/eden_log.txt | tail -n 20" > "$OUT/eden_log_key.txt" || true
echo "[done] $OUT"
