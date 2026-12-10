#!/opt/homebrew/bin/bash
# pad.sh <btn> [hold_s]   btn: a(south) b(east) x(north) y(west) l r zl zr start select up down left right
#        pad.sh stick <x> <y> <hold_s>   left stick, -32767..32767
#        pad.sh rstick <x> <y> <hold_s>  right stick (ABS_Z / ABS_RZ)
# Writes raw evdev events to the built-in controller so apps see a real gamepad.
DEV=/dev/input/event3
syn="sendevent $DEV 0 0 0"
case $1 in
  stick) adb shell "sendevent $DEV 3 0 $2; sendevent $DEV 3 1 $3; $syn; sleep $4; sendevent $DEV 3 0 0; sendevent $DEV 3 1 0; $syn"; exit;;
  rstick) adb shell "sendevent $DEV 3 2 $2; sendevent $DEV 3 5 $3; $syn; sleep $4; sendevent $DEV 3 2 0; sendevent $DEV 3 5 0; $syn"; exit;;
  up)    adb shell "sendevent $DEV 3 17 -1; $syn; sleep ${2:-0.15}; sendevent $DEV 3 17 0; $syn"; exit;;
  down)  adb shell "sendevent $DEV 3 17 1; $syn; sleep ${2:-0.15}; sendevent $DEV 3 17 0; $syn"; exit;;
  left)  adb shell "sendevent $DEV 3 16 -1; $syn; sleep ${2:-0.15}; sendevent $DEV 3 16 0; $syn"; exit;;
  right) adb shell "sendevent $DEV 3 16 1; $syn; sleep ${2:-0.15}; sendevent $DEV 3 16 0; $syn"; exit;;
esac
declare -A C=([a]=304 [b]=305 [x]=307 [y]=308 [l]=310 [r]=311 [zl]=312 [zr]=313 [select]=314 [start]=315)
k=${C[$1]}; [ -z "$k" ] && { echo "unknown $1"; exit 1; }
adb shell "sendevent $DEV 1 $k 1; $syn; sleep ${2:-0.15}; sendevent $DEV 1 $k 0; $syn"
