#!/usr/bin/env bash
# Metroid Prime Remastered one-hour soak in Reactor Core Entrance (the Frigate's last Morph Ball room before the
# Parasite Queen), loaded from the slot-2 bench save at the save station next door.
#
#   [DRIVER_ZIP=Mesa-...zip] [EXTRA_INI="Section.key=v ..."] [CHEAT=1|0] [MINUTES=60] [BLOCK=240] bash mpr_soak.sh LABEL
#
# From the moment the game is loaded, record_soak.py records SurfaceFlinger frame times and telemetry for MINUTES
# (from cold: no pre-heat). Input alternates BLOCK-second blocks: Morph Ball rolling a circle, then first person
# strafing with view sweeps and a charged shot at the turrets. Every block start is a marker in events.jsonl; a
# screenshot is taken at each block boundary (screencap perturbs frame pacing; those instants are logged as "snap"
# events so the card can exclude them).
# Safety as in mpr_hot.sh: device lock, no debug props, owner save verified before and restored + verified after,
# promoted ini restored, cheat removed.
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
MINUTES=${MINUTES:-60}; BLOCK=${BLOCK:-240}; CHEAT=${CHEAT:-1}
DRIVER_ZIP=${DRIVER_ZIP:-}; EXTRA_INI=${EXTRA_INI:-}
OUT=$W/soak-$LABEL; mkdir -p "$OUT/milestones"
IN=$W/in.sh
REC_PID=

mark() { python3 -c 'import json,sys,time; print(json.dumps({"wall_ts": round(time.time(),3), "event": sys.argv[1], "note": sys.argv[2]}))' "$1" "$2" >> "$OUT/events.jsonl"; }
snap() { mark snap "$1"; adb exec-out screencap -p > "$OUT/milestones/$1.png"; sips -Z 800 "$OUT/milestones/$1.png" >/dev/null; }
cleanup() {
    set +e
    if [ -n "$REC_PID" ] && kill -0 "$REC_PID" 2>/dev/null; then kill -TERM "$REC_PID"; wait "$REC_PID"; fi
    adb logcat -d | grep -iE 'MESA|panvk|kbase|fault|DEVICE_LOST|Fatal|SIGSEGV' | tail -n 80 > "$OUT/final_logcat_key.txt" 2>/dev/null
    adb shell "tail -n 60 /sdcard/Android/data/$EDEN_PKG/files/log/eden_log.txt" > "$OUT/final_eden_log_tail.txt" 2>/dev/null
    adb shell am force-stop $EDEN_PKG >/dev/null 2>&1
    adb shell rm -rf "$CHEAT_DIR" >/dev/null 2>&1
    [ -f "$OUT/promoted_ini.bak" ] && { adb push "$OUT/promoted_ini.bak" "$DEV_INI" >/dev/null 2>&1; adb shell chmod 664 "$DEV_INI" >/dev/null 2>&1; }
    bash "$W/mpr_save.sh" restore-owner
    adb shell svc power stayon false >/dev/null 2>&1
    bash "$H/devlock.sh" release >/dev/null 2>&1
}
trap cleanup EXIT

bash "$H/devlock.sh" take "mpr-soak-$LABEL"
adb shell am force-stop dev.eden.eden_emulator $EDEN_PKG
bad=$(adb shell 'getprop | grep -E "debug\.(eden|mesa)" | grep -v "\[\]$" || true' | tr -d '\r')
[ -z "$bad" ] || { echo "debug props set: $bad" >&2; exit 2; }
bash "$W/mpr_save.sh" verify-owner
bash "$W/mpr_save.sh" push-bench
adb pull "$DEV_INI" "$OUT/promoted_ini.bak" >/dev/null
if [ -n "$DRIVER_ZIP" ]; then python3 -I "$H/pgcfg.py" $TID "GpuDriver.driver_path=$DRV_DIR/$DRIVER_ZIP"; fi
# shellcheck disable=SC2086
if [ -n "$EXTRA_INI" ]; then python3 -I "$H/pgcfg.py" $TID $EXTRA_INI; fi
if [ "$CHEAT" = 1 ]; then adb shell mkdir -p "$CHEAT_DIR/cheats"; adb push "$W/cheat-infhp.txt" "$CHEAT_DIR/cheats/$BID.txt" >/dev/null; fi
adb pull "$DEV_INI" "$OUT/run_ini.ini" >/dev/null
adb shell "grep -E '^driver_path=' $DEV_INI" | tee "$OUT/driver.txt"
{ echo "label=$LABEL driver_zip=${DRIVER_ZIP:-promoted} extra_ini=$EXTRA_INI cheat=$CHEAT minutes=$MINUTES block=$BLOCK"; date; } > "$OUT/config.txt"

adb logcat -c || true
adb shell svc power stayon usb; adb shell input keyevent WAKEUP; adb shell wm dismiss-keyguard >/dev/null 2>&1 || true
adb shell monkey -p $EDEN_PKG -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; sleep 10
bash "$H/launch.sh" "$ROM" >/dev/null
sleep 20
bash "$W/load_slot2.sh" "$OUT"
adb shell "grep -iE 'cheat|Loading .*0100121|driver' /sdcard/Android/data/$EDEN_PKG/files/log/eden_log.txt | tail -n 30" > "$OUT/startup_eden_log.txt" || true

python3 -u "$W/record_soak.py" --duration "$((MINUTES * 60))" --outdir "$OUT" > "$OUT/recorder.log" 2>&1 &
REC_PID=$!
echo "$REC_PID" > "$OUT/recorder.pid"
mark start "save station spawn"
bash "$W/spot_rce.sh" enter
snap min_00

end=$(( $(date +%s) + MINUTES * 60 ))
b=0
while [ "$(date +%s)" -lt "$end" ] && kill -0 "$REC_PID" 2>/dev/null; do
    left=$(( end - $(date +%s) )); secs=$(( left < BLOCK ? left : BLOCK ))
    [ "$secs" -le 0 ] && break
    if [ $((b % 2)) = 0 ]; then
        mark block "ball $b"
        bash "$W/spot_rce.sh" loop "$secs" || { mark error "Eden process changed"; echo "[soak] Eden crashed or restarted" >&2; kill -TERM "$REC_PID"; break; }
        bash "$W/spot_rce.sh" leave
    else
        mark block "fp $b"
        $IN d:zr w:2.0 u:zr w:0.6 >/dev/null     # charged shot down the room
        bash "$W/spot_rcefp.sh" loop "$((secs - 3))" || { mark error "Eden process changed"; echo "[soak] Eden crashed or restarted" >&2; kill -TERM "$REC_PID"; break; }
        $IN p:y:0.15 w:1.2 >/dev/null              # back into the ball
    fi
    b=$((b + 1))
    snap "min_$(printf %02d $(( (MINUTES * 60 - (end - $(date +%s))) / 60 )))"
    if ! adb shell 'dumpsys activity activities | grep topResumedActivity' | grep -q EmulationActivity; then
        mark error "Eden left the game"; echo "[soak] Eden is no longer in the game" >&2; kill -TERM "$REC_PID"; break
    fi
done
mark end "soak end"
snap final
wait "$REC_PID" || true
REC_PID=
echo "[soak] done $OUT"; tail -n 3 "$OUT/recorder.log"
