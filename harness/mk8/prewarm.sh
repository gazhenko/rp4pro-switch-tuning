#!/bin/bash
# prewarm.sh TARGET_MILLIC [MAXSEC] : spin all 8 CPUs on the device until the AP sensor reaches TARGET (or MAXSEC),
# so the first run of a chain starts from the same heat as the ones after it. Spinners stop on a stop file.
T=${1:-47500}; MAX=${2:-1200}; F=/data/local/tmp/prewarm.stop
temps() { adb shell 'for z in /sys/class/thermal/thermal_zone*; do t=$(cat $z/type); case $t in mtktsAP) a=$(cat $z/temp);; mtktscpu) c=$(cat $z/temp);; esac; done; echo $a $c' | tr -d '\r'; }
# The adb shell stays open while its spinners run, so it is started in the background and the stop file ends both.
adb shell "rm -f $F; for i in 0 1 2 3 4 5 6 7; do (while [ ! -f $F ]; do :; done) & done; wait" >/dev/null 2>&1 & SPIN=$!
trap 'adb shell "touch '$F'"; sleep 2; kill $SPIN 2>/dev/null; adb shell "rm -f '$F'"' EXIT
t0=$(date +%s)
while :; do read -r a c <<<"$(temps)"; echo "[prewarm] t+$(( $(date +%s) - t0 ))s AP=$a CPU=$c"; [ "${a:-0}" -ge "$T" ] && break; [ $(( $(date +%s) - t0 )) -ge $MAX ] && break; sleep 30; done
