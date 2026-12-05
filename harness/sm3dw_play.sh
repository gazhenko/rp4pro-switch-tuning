#!/bin/bash
# Scripted ~35 s of 1-1 gameplay input (run forward/back, jump, strafe; stays in the opening area so Mario survives) while bench.py records.
H=$(dirname "$0"); D=/dev/input/event3
python3 -I $H/bench.py "$1" ${SECS:-35} | head -1 &
for i in $(seq 1 ${LOOPS:-3}); do
  adb shell "sendevent $D 3 1 -32000; sendevent $D 0 0 0; sleep 1.5; sendevent $D 1 304 1; sendevent $D 0 0 0; sleep 0.4; sendevent $D 1 304 0; sendevent $D 0 0 0; sendevent $D 3 1 32000; sendevent $D 0 0 0; sleep 1.6; sendevent $D 3 1 0; sendevent $D 3 0 25000; sendevent $D 0 0 0; sleep 0.8; sendevent $D 3 0 -25000; sendevent $D 0 0 0; sleep 0.8; sendevent $D 3 0 0; sendevent $D 3 1 0; sendevent $D 0 0 0"
  sleep 3
done
wait
