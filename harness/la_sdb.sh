#!/bin/bash
# la_sdb.sh <label> <per-game ini to use>: Link's Awakening in the Eden RP4 app with Eden's and Mesa's pipeline caches off and
# BIFROST_MESA_DEBUG=${SDB:-shaderdb} written to files/sdb.txt (pulled to results/counters/<label>-sdb.txt). Longer boot/load
# waits than run_la_bench.sh because every shader compiles. Restores the app's LA ini (configs/per-game-rp4) and caches.
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; INI=$2
export EDEN_PKG=dev.eden.eden_emulator.rp4
D=/sdcard/Android/data/$EDEN_PKG/files; F=$D/sdb.txt; C=$D/config/custom/01006BB00C6F0000.ini
adb shell am force-stop $EDEN_PKG
adb push "$INI" $C >/dev/null; adb shell chmod 664 $C
adb shell "rm -f $F; setprop debug.mesa.bifrost.mesa.debug ${SDB:-shaderdb}; setprop debug.mesa.panvk.stderr $F; setprop debug.mesa.shader.cache.disable true"
bash $H/title.sh $L "The Legend of Zelda Link’s Awakening [01006BB00C6F0000][v0].nsp" ${BOOT_S:-100} Renderer.use_vulkan_driver_pipeline_cache=false >/dev/null
bash $H/pad.sh a 0.3; sleep 15; bash $H/pad.sh start; sleep 12
adb shell "sendevent /dev/input/event3 1 310 1; sendevent /dev/input/event3 1 311 1; sendevent /dev/input/event3 0 0 0; sleep 0.3; sendevent /dev/input/event3 1 310 0; sendevent /dev/input/event3 1 311 0; sendevent /dev/input/event3 0 0 0"
sleep 10
for i in 1 2 3; do bash $H/pad.sh down; sleep 0.6; done
bash $H/pad.sh a 0.3; sleep 3; bash $H/pad.sh a 0.3; sleep ${LOAD_S:-60}
bash $H/shot.sh $L-spawn >/dev/null
( bash $H/pad.sh stick 0 32767 1.5; for k in 1 2 3; do bash $H/pad.sh stick -32767 0 3; bash $H/pad.sh stick 0 32767 1.5; bash $H/pad.sh stick 32767 0 3; bash $H/pad.sh stick 0 -32767 1.5; done )
bash $H/shot.sh $L-end >/dev/null
adb shell am force-stop $EDEN_PKG
mkdir -p $R/results/counters; adb pull $F $R/results/counters/$L-sdb.txt >/dev/null
adb shell "setprop debug.mesa.bifrost.mesa.debug ''; setprop debug.mesa.panvk.stderr ''; setprop debug.mesa.shader.cache.disable ''; rm -f $F"
adb push $R/configs/per-game-rp4/01006BB00C6F0000.ini $C >/dev/null; adb shell chmod 664 $C
python3 -I $H/setcfg.py Renderer.use_vulkan_driver_pipeline_cache=true >/dev/null
ls -la $R/results/counters/$L-sdb.txt
