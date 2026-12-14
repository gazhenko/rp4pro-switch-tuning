#!/bin/bash
# Hold or release a request with MediaTek's power service on the RP4 Pro, from adb
# without root, and read back what the kernel did with it.
#
#   power_request.sh hold <ms> <resource> <value> [<resource> <value> ...]
#       Prints the handle. The request ends by itself after <ms>.
#   power_request.sh release <handle>
#   power_request.sh show
#       Parked cores, hardware clocks, and any clock limits in force.
#
# Resources checked on this firmware (decimal, as `service call` needs them):
#   8421376  (0x00808000)  keep every CPU core in use; value 1
#   4194304  (0x00400000)  clock floor for cpu0-3 in kHz
#   4194560  (0x00400100)  clock floor for cpu4-6 in kHz
#   4194816  (0x00400200)  clock floor for cpu7 in kHz
#   4210688  (0x00404000)  clock cap for cpu0-3 in kHz
#   4210944  (0x00404100)  clock cap for cpu4-6 in kHz
#   4211200  (0x00404200)  clock cap for cpu7 in kHz
# A floor of 3000000 means the top step. A cap should name a step from
# scaling_available_frequencies.
#
# Transactions 22 (acquire) and 23 (release) are the positions of perfLockAcquire and
# perfLockRelease in this firmware's com.mediatek.powerhalmgr.IPowerHalMgr.
#
# Read the hardware clock nodes below, not scaling_cur_freq. That file shows the
# governor's last request and stays low while a floor holds the clock at the top.
set -eu
: "${ANDROID_SERIAL:=JY202401020405276}"
export ANDROID_SERIAL
case "${1:-}" in
  hold)
    ms=$2; shift 2
    [ $# -gt 0 ] && [ $(($# % 2)) -eq 0 ] || { echo "need resource/value pairs" >&2; exit 2; }
    args=""; for v in "$@"; do args="$args i32 $v"; done
    out=$(adb shell "service call power_hal_mgr_service 22 i32 0 i32 $ms i32 $#$args")
    hex=$(echo "$out" | sed -nE 's/.*Parcel\(00000000 ([0-9a-f]{8}).*/\1/p')
    [ -n "$hex" ] || { echo "no handle: $out" >&2; exit 1; }
    echo $((16#$hex))
    ;;
  release)
    adb shell "service call power_hal_mgr_service 23 i32 $2" >/dev/null
    ;;
  show)
    adb shell '
      echo "parked cores: [$(cat /sys/devices/system/cpu/sched_isolated)]"
      for c in LL L B; do echo "hardware clock $c: $(cat /proc/cpufreq/MT_CPU_DVFS_$c/cpufreq_freq)"; done
      cat /proc/perfmgr/boost_ctrl/cpu_ctrl/current_freq'
    ;;
  *)
    sed -n '2,10p' "$0" >&2; exit 2
    ;;
esac
