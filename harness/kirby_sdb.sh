#!/bin/bash
# kirby_sdb.sh <label> [setprop k=v ...]: Kirby from boot (online prompt -> "Do Not Use") into the first island,
# caches off + shaderdb stats, 20 s bench while running left/right. Prints fps/GPU and vertex/fragment spill totals.
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; shift
F=/sdcard/Android/data/dev.eden.eden_emulator/files/sdb.txt
adb shell am force-stop dev.eden.eden_emulator
adb shell "rm -f $F; setprop debug.mesa.bifrost.mesa.debug shaderdb; setprop debug.mesa.panvk.stderr $F; setprop debug.mesa.shader.cache.disable true"
for kv in "$@"; do adb shell setprop ${kv%%=*} ${kv#*=}; done
bash $H/title.sh $L "Kirby and the Forgotten Land [01004D300C5AE000][v0](eShop).nsp" 60 Renderer.use_vulkan_driver_pipeline_cache=false >/dev/null
for i in $(seq 1 30); do bash $H/pad.sh a 0.25; sleep 4; done
bash $H/pad.sh left 0.3; sleep 1; bash $H/pad.sh a 0.3; sleep 6
for i in $(seq 1 35); do bash $H/pad.sh a 0.25; sleep 4; done
bash $H/shot.sh $L >/dev/null
(for k in 1 2 3 4 5 6; do bash $H/pad.sh stick -32000 0 2; bash $H/pad.sh stick 32000 0 2; done) >/dev/null 2>&1 &
echo "$L: $(python3 -I $H/bench.py $L 20 2>&1 | grep -oE '"(fps_avg|ft_ms_p50|gpu_load_pct_avg)": [0-9.]+' | tr '\n' ' ')"; wait
adb shell am force-stop dev.eden.eden_emulator
adb pull $F $R/results/counters/$L-shaderdb.txt >/dev/null
adb shell "setprop debug.mesa.bifrost.mesa.debug ''; setprop debug.mesa.panvk.stderr ''; setprop debug.mesa.shader.cache.disable ''; rm -f $F"
for kv in "$@"; do adb shell setprop ${kv%%=*} "''"; done
python3 -I $H/setcfg.py Renderer.use_vulkan_driver_pipeline_cache=true >/dev/null
python3 -I - $R/results/counters/$L-shaderdb.txt <<'PY'
import re,sys,collections
t=collections.defaultdict(lambda:[0,0,0,0.0])
for l in open(sys.argv[1]):
    m=re.search(r'MESA_SHADER_(\w+) shader: \d+ instrs, ([\d.]+) cycles.* (\d+):(\d+) spills:fills',l)
    if m: x=t[m.group(1)]; x[0]+=1; x[1]+=int(m.group(3)); x[2]+=int(m.group(4)); x[3]+=float(m.group(2))
for k,v in t.items(): print(f"  {k}: {v[0]} shaders, spills {v[1]}, fills {v[2]}, sum cycles {v[3]:.0f}")
PY
