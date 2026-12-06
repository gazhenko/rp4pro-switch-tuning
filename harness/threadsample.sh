#!/system/bin/sh
# threadsample.sh <pid> <seconds> <interval_s>: per-thread utime+stime (ticks) and CPU clocks, for frame-drop analysis.
P=$1; I=$3
i=0
while [ $i -lt $(( $2 * 2 )) ]; do
  echo "T $(cat /proc/uptime | cut -d' ' -f1)"
  for t in /proc/$P/task/*; do
    read -r line < $t/stat 2>/dev/null && echo "$line" | awk '{c=$0; sub(/^[^(]*\(/,"",c); sub(/\).*/,"",c); n=split($0,a," "); print "S", c, a[n-38], a[n-37], a[n-13]}'
  done
  echo "F $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq) $(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq) $(cat /sys/devices/system/cpu/cpu7/cpufreq/scaling_cur_freq)"
  sleep $I; i=$((i+1))
done
