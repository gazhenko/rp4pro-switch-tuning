#!/bin/bash
# shot.sh name [wait_s] : screenshot downscaled to 800px wide (scale 1.6675 to device coords)
S=/private/tmp/claude-501/-Users-jemmygazhenko--t3-scratch-2026-12-05-are-you-able-to-connect-b809bac0/34db2899-3627-4415-b149-dec6c4cc76cf/scratchpad/shots
sleep ${2:-1.5}
adb exec-out screencap -p > $S/$1.png && sips -Z 800 $S/$1.png >/dev/null && echo $S/$1.png
