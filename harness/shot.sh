#!/bin/bash
# shot.sh name [wait_s] : screenshot downscaled to 800px wide (scale 1.6675 to device coords)
S=$(cd "$(dirname "$0")/.." && pwd)/shots; mkdir -p $S
sleep ${2:-1.5}
adb exec-out screencap -p > $S/$1.png && sips -Z 800 $S/$1.png >/dev/null && echo $S/$1.png
