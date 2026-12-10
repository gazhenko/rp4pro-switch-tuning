#!/bin/bash
# mpr_memwatch.sh <label> <minutes>: Metroid to the frigate (run_mpr_bench navigation), then keep walking/firing for
# <minutes> while sampling memory every 3 s. Guard: force-stop when MemAvailable < 1500 MB. EDEN_PKG selects the app.
H=$(cd "$(dirname "$0")" && pwd); L=$1; MIN=${2:-12}; P=${EDEN_PKG:-dev.eden.eden_emulator}
O=${OUT:-$(cd "$(dirname "$0")/.." && pwd)/results/memwatch}/memwatch-$L.tsv
echo -e "t_s\tphase\tmemavail_mb\tswapfree_mb\trss_mb\tanon_mb\tfile_mb\tshmem_mb\tswap_mb\tgfx_mb\tfps_note" > $O
T0=$(date +%s); PH=boot
sample() {
  pid=$(adb shell pidof $P 2>/dev/null | tr -d '\r'); [ -z "$pid" ] && { echo "$(( $(date +%s)-T0 ))	$PH	noproc" >> $O; return 1; }
  m=$(adb shell "grep -E '^(MemAvailable|SwapFree):' /proc/meminfo; grep -E '^(VmRSS|RssAnon|RssFile|RssShmem|VmSwap):' /proc/$pid/status" | awk '{print $2}' | tr '\n' ' ')
  set -- $m
  g=""; [ $(( ($(date +%s)-T0) % 60 )) -lt 3 ] && g=$(adb shell dumpsys meminfo $pid 2>/dev/null | awk '/^ +(GL mtrack|Graphics|EGL mtrack|Gfx dev)/{s+=$3} END{print int(s/1024)}')
  echo -e "$(( $(date +%s)-T0 ))\t$PH\t$(( $1/1024 ))\t$(( $2/1024 ))\t$(( $3/1024 ))\t$(( $4/1024 ))\t$(( $5/1024 ))\t$(( $6/1024 ))\t$(( $7/1024 ))\t$g" >> $O
  if [ $(( $1/1024 )) -lt 1500 ]; then echo "GUARD: MemAvailable $(( $1/1024 )) MB at $(( $(date +%s)-T0 )) s, stopping $P"; adb shell am force-stop $P; return 2; fi
}
( while true; do sample; r=$?; [ $r = 2 ] && exit 0; PH=$(cat $O.phase 2>/dev/null || echo boot); sleep 3; done ) &
MON=$!
echo boot > $O.phase
bash $H/title.sh $L "Metroid Prime Remastered [010012101468C000][v0].nsp" 75 >/dev/null
for i in 1 2 3 4 5 6 7; do bash $H/pad.sh a 0.2; sleep 6; done
sleep 25; bash $H/pad.sh start 0.2; echo cutscene > $O.phase; sleep 95
bash $H/shot.sh $L-pre >/dev/null; echo play > $O.phase
END=$(( $(date +%s) + MIN*60 ))
while [ $(date +%s) -lt $END ] && kill -0 $MON 2>/dev/null; do
  bash $H/pad.sh stick 0 -32767 3; bash $H/pad.sh a 0.2; bash $H/pad.sh stick 25000 -20000 2; bash $H/pad.sh stick -32767 0 1.5
  bash $H/pad.sh stick 0 32767 2; bash $H/pad.sh a 0.2; bash $H/pad.sh stick -25000 20000 2; bash $H/pad.sh stick 32767 0 1.5
done >/dev/null 2>&1
bash $H/shot.sh $L-end >/dev/null
kill $MON 2>/dev/null; adb shell am force-stop $P
column -t $O | awk 'NR==1 || NR%3==0' | tail -60
