#!/bin/bash
# run_pbd_outdoor.sh <label> [Section.key=value ...]
# Pokemon Brilliant Diamond outdoors (Twinleaf Town): Continue (save at the living-room door), walk out,
# then loop on the path south of the house while benching SECS (default 30) s.
set -e; H=$(cd "$(dirname "$0")" && pwd); L=$1; shift
bash $H/title.sh $L "Pokemon Brilliant Diamond [0100000011D90000][v0](eShop).nsp" ${BOOT_S:-55} "$@" >/dev/null
for i in 1 2 3; do bash $H/pad.sh a 0.1; sleep 5; done; sleep 10
bash $H/pad.sh stick 0 32767 3.5; sleep 2
(for k in 1 2 3 4 5; do bash $H/pad.sh stick 32767 0 2; bash $H/pad.sh stick 0 32767 1.2; bash $H/pad.sh stick -32767 0 2; bash $H/pad.sh stick 0 -32767 1.2; done) &
sleep 2
python3 $H/bench.py $L ${SECS:-30} 2>&1 | tail -2 | head -1; wait; bash $H/shot.sh $L-end >/dev/null
