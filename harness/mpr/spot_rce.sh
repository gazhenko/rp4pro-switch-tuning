#!/usr/bin/env bash
# spot_rce.sh enter|loop SECS|leave : Reactor Core Entrance, Morph Ball rolling in a small circle.
# enter assumes Samus just spawned in the save station facing its door.
# loop exits 9 (sending no more input) as soon as Eden's process changes or disappears, so a crash never leaves
# scripted input running in Eden's game list.
W="$(cd "$(dirname "$0")" && pwd)"; IN=$W/in.sh; PKG=dev.eden.eden_emulator.rp4
case $1 in
  enter) $IN ls:0:-32767 w:1.0 z p:zr:0.15 w:1.2 ls:0:-32767 w:2.6 z w:0.8 p:y:0.15 w:1.5 ;;
  loop)  end=$(( $(date +%s) + ${2:-20} )); pid0=$(adb shell pidof $PKG | tr -d '\r')
         while [ "$(date +%s)" -lt "$end" ]; do
           [ -n "$pid0" ] && [ "$(adb shell pidof $PKG | tr -d '\r')" = "$pid0" ] || { echo "[spot] Eden process changed ($pid0)" >&2; exit 9; }
           $IN ls:0:-32767 w:0.35 ls:23170:-23170 w:0.35 ls:32767:0 w:0.35 ls:23170:23170 w:0.35 \
               ls:0:32767 w:0.35 ls:-23170:23170 w:0.35 ls:-32767:0 w:0.35 ls:-23170:-23170 w:0.35 z >/dev/null
         done ;;
  leave) $IN p:y:0.15 w:1.2 ;;
esac
