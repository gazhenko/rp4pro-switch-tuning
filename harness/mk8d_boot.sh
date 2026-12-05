#!/bin/bash
# mk8d_boot.sh <tag> [Section.key=value ...]: apply cfg, launch MK8D, wait 60s, report crash lines, screenshot
H=$(dirname "$0"); T=$1; shift
python3 -I $H/setcfg.py "$@"; adb logcat -c
bash $H/launch.sh "Mario Kart 8 Deluxe [0100152000022000][v0].nsp" >/dev/null
sleep 60
adb logcat -d | grep YuzuNative | grep -E 'Critical|ExceptionRaised|Unmapped' | grep -v 'Unmapped @' | head -3
echo "unmapped-reads: $(adb logcat -d | grep -c 'Unmapped @')"
bash $H/shot.sh "$T" 0
