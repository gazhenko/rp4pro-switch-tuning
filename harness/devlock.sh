#!/bin/bash
# devlock.sh take <label> | release : shared-device lock (/data/local/tmp/bench.lock) used with the Skyrim
# benchmarking thread. take waits while the other thread holds it.
ME=${DEVLOCK_OWNER:-switch-tuning}; F=/data/local/tmp/bench.lock
case "$1" in
  take) while o=$(adb shell cat $F 2>/dev/null) && [ -n "$o" ] && [ "${o%%:*}" != "$ME" ]; do echo "waiting for lock: $o" >&2; sleep 30; done
        adb shell "echo $ME:${2:-run}:\$(date +%s) > $F" ;;
  release) o=$(adb shell cat $F 2>/dev/null); [ "${o%%:*}" = "$ME" ] && adb shell rm -f $F ;;
esac
