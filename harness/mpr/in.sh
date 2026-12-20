#!/opt/homebrew/bin/bash
# in.sh tok... : one adb shell script. Tokens:
#  d:BTN / u:BTN      press/release (a b x y l r zl zr start select)
#  p:BTN:S            press for S seconds
#  ls:X:Y / rs:X:Y    set left/right stick (-32767..32767), stays until changed
#  hat:X:Y            dpad (-1/0/1)
#  w:S                sleep S
#  z                  release sticks/dpad
# Ends with all sticks centered and listed buttons released.
DEV=/dev/input/event3
declare -A C=([a]=304 [b]=305 [x]=307 [y]=308 [l]=310 [r]=311 [zl]=312 [zr]=313 [select]=314 [start]=315)
S="SY(){ sendevent $DEV 0 0 0; };"
for t in "$@"; do IFS=: read -r op a b c <<<"$t"
  case $op in
    d) S+="sendevent $DEV 1 ${C[$a]} 1;SY;";;
    u) S+="sendevent $DEV 1 ${C[$a]} 0;SY;";;
    p) S+="sendevent $DEV 1 ${C[$a]} 1;SY;sleep $b;sendevent $DEV 1 ${C[$a]} 0;SY;";;
    ls) S+="sendevent $DEV 3 0 $a;sendevent $DEV 3 1 $b;SY;";;
    rs) S+="sendevent $DEV 3 2 $a;sendevent $DEV 3 5 $b;SY;";;
    hat) S+="sendevent $DEV 3 16 $a;sendevent $DEV 3 17 $b;SY;";;
    w) S+="sleep $a;";;
    z) S+="sendevent $DEV 3 0 0;sendevent $DEV 3 1 0;sendevent $DEV 3 2 0;sendevent $DEV 3 5 0;sendevent $DEV 3 16 0;sendevent $DEV 3 17 0;SY;";;
    *) echo "bad token $t" >&2; exit 2;;
  esac
done
S+="sendevent $DEV 3 0 0;sendevent $DEV 3 1 0;sendevent $DEV 3 2 0;sendevent $DEV 3 5 0;SY;"
adb shell "$S"
