#!/usr/bin/env bash
# spot_rcefp.sh enter|loop SECS|leave : Reactor Core Entrance, first person: strafe left/right, sweep the view.
# loop exits 9 as soon as Eden's process changes or disappears (see spot_rce.sh).
W="$(cd "$(dirname "$0")" && pwd)"; IN=$W/in.sh; PKG=dev.eden.eden_emulator.rp4
case $1 in
  enter) : ;;
  loop)  end=$(( $(date +%s) + ${2:-20} )); pid0=$(adb shell pidof $PKG | tr -d '\r')
         while [ "$(date +%s)" -lt "$end" ]; do
           [ -n "$pid0" ] && [ "$(adb shell pidof $PKG | tr -d '\r')" = "$pid0" ] || { echo "[spot] Eden process changed ($pid0)" >&2; exit 9; }
           $IN ls:-32767:0 rs:9000:0 w:1.2 ls:32767:0 rs:-9000:0 w:1.2 ls:32767:0 rs:9000:0 w:1.2 ls:-32767:0 rs:-9000:0 w:1.2 z >/dev/null
         done ;;
  leave) : ;;
esac
