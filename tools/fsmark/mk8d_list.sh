#!/bin/bash
# mk8d_list.sh <label> <list file on laptop>: MK8D intro on PanVK 6n marking exactly the listed FS hashes; full FS log -> $S/fslog-<label>.txt
S=$(dirname "$0"); L=$1; F=$2; D=/sdcard/Android/data/dev.eden.eden_emulator.rp4/files/fsmark.txt
adb shell settings put global stay_on_while_plugged_in 3; adb shell input keyevent KEYCODE_WAKEUP
adb push $F $D >/dev/null
adb shell setprop debug.mesa.panvk.rp4.fsmark.n 1; adb shell setprop debug.mesa.panvk.rp4.fsmark.k 0; adb shell setprop debug.mesa.panvk.rp4.fsmark.file $D
adb shell setprop debug.mesa.shader.cache.disable true; adb logcat -c; adb logcat -G 16M >/dev/null 2>&1
bash $S/mk8d_drv.sh mk8d-$L Mesa-PanVK-26.3.1-rp4-g77-6n.zip $S/nocache.ini 2>&1 | grep -v pushed
adb logcat -d -v epoch | grep -E "rp4 fs(all|mark)" > $S/fslog-$L.txt
echo "all $(grep -c fsall $S/fslog-$L.txt) marked $(grep -c 'fsmark: [0-9a-f]\{8\}' $S/fslog-$L.txt)"
for p in debug.mesa.panvk.rp4.fsmark.n debug.mesa.panvk.rp4.fsmark.k debug.mesa.panvk.rp4.fsmark.file debug.mesa.shader.cache.disable; do adb shell "setprop $p ''"; done
adb shell mv /sdcard/Android/data/dev.eden.eden_emulator.rp4/files/config/custom/0100152000022000.ini /sdcard/Android/data/dev.eden.eden_emulator.rp4/files/config/custom/0100152000022000.ini.cur
