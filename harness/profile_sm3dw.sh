#!/bin/bash
# profile_sm3dw.sh <label> [Section.key=value ...]
# Runs the SM3DW 1-1 play bench and captures 15 s of device-wide Mali hardware counters during gameplay
# (tools/malicnt, no root). Output: results/counters/<label>.bin plus the bench JSON line.
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); L=$1; shift
mkdir -p $R/results/counters
adb push $R/tools/malicnt/malicnt /data/local/tmp/ >/dev/null; adb shell chmod 755 /data/local/tmp/malicnt
( sleep ${CAP_AT:-122}; adb shell /data/local/tmp/malicnt 15 /data/local/tmp/cap.bin 200 2>&1 | head -1 >&2; adb pull /data/local/tmp/cap.bin $R/results/counters/$L.bin >/dev/null ) &
bash $H/run_sm3dw_play.sh "$L" "$@" 2>&1 | grep "^{"
wait
