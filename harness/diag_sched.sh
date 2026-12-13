# Runs on the device. Prints wake/run accounting for Mali kernel workers and Eden threads, and idle-state counters.
echo "T $(date +%s.%3N)"
for t in $(pgrep "kworker/u1"); do
  echo "K $t $(cat /proc/$t/schedstat 2>/dev/null) $(cut -d' ' -f39 /proc/$t/stat 2>/dev/null) $(cat /proc/$t/comm 2>/dev/null)"
done
P=$(pidof dev.eden.eden_emulator.rp4)
for d in /proc/$P/task/*; do
  echo "E ${d##*/} $(cat $d/schedstat 2>/dev/null) $(cut -d')' -f2 $d/stat 2>/dev/null | cut -d' ' -f38) $(cat $d/comm 2>/dev/null)"
done
for c in 0 1 2 3 4 5 6 7; do
  for s in 0 1 2 3; do
    b=/sys/devices/system/cpu/cpu$c/cpuidle/state$s
    echo "I $c $(cat $b/name) $(cat $b/usage) $(cat $b/time)"
  done
done
for p in 0 4 7; do
  echo "F $p $(cat /sys/devices/system/cpu/cpufreq/policy$p/stats/time_in_state | tr '\n' ' ')"
done
