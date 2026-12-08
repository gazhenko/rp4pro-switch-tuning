#!/bin/bash
# acnh_sdb.sh <label> [setprop k=v ...]: Animal Crossing intro (Nook counter, fresh boot, ~45 A presses), compile
# with the driver's and Eden's pipeline caches off and shaderdb stats on, bench 15 s.
# Writes results/counters/<label>-shaderdb.txt and prints fps + spill totals. Props are cleared afterwards.
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; shift
F=/sdcard/Android/data/dev.eden.eden_emulator/files/sdb.txt
adb shell am force-stop dev.eden.eden_emulator
adb shell "rm -f $F; setprop debug.mesa.bifrost.mesa.debug shaderdb; setprop debug.mesa.panvk.stderr $F; setprop debug.mesa.shader.cache.disable true"
for kv in "$@"; do adb shell setprop ${kv%%=*} ${kv#*=}; done
bash $H/title.sh $L "Animal Crossing New Horizons [01006F8002326000][v0](eShop).nsp" 60 Renderer.use_vulkan_driver_pipeline_cache=false >/dev/null
for i in $(seq 1 45); do bash $H/pad.sh a 0.25; sleep 3; done; sleep 10
bash $H/shot.sh $L >/dev/null
echo "$L: $(python3 -I $H/bench.py $L 15 2>&1 | grep -oE '"(fps_avg|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' ')"
adb shell am force-stop dev.eden.eden_emulator
adb pull $F $R/results/counters/$L-shaderdb.txt >/dev/null
adb shell "setprop debug.mesa.bifrost.mesa.debug ''; setprop debug.mesa.panvk.stderr ''; setprop debug.mesa.shader.cache.disable ''; rm -f $F"
for kv in "$@"; do adb shell setprop ${kv%%=*} "''"; done
python3 -I $H/setcfg.py Renderer.use_vulkan_driver_pipeline_cache=true >/dev/null
python3 -I - $R/results/counters/$L-shaderdb.txt <<'PY'
import re,sys
sp=fi=n=cyc=0
for l in open(sys.argv[1]):
    m=re.search(r'MESA_SHADER_FRAGMENT shader: \d+ instrs, ([\d.]+) cycles.* (\d+):(\d+) spills:fills',l)
    if m: n+=1; cyc+=float(m.group(1)); sp+=int(m.group(2)); fi+=int(m.group(3))
print(f"  fragment shaders {n}, spills {sp}, fills {fi}, sum cycles {cyc:.0f}")
PY
