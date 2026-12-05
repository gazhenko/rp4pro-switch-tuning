#!/bin/bash
# launch.sh "<file name in Games/roms/switch>"  -> start Eden on that game
ENC=$(python3 -I -c 'import sys,urllib.parse as u;print(u.quote("2C32-CEEB:Games/roms/switch/"+sys.argv[1],safe=""))' "$1")
TREE=$(python3 -I -c 'import urllib.parse as u;print(u.quote("2C32-CEEB:Games/roms/switch",safe=""))')
URI="content://com.android.externalstorage.documents/tree/$TREE/document/$ENC"
adb shell am start -a android.intent.action.VIEW -t application/octet-stream -d "\"$URI\"" -n ${EDEN_PKG:-dev.eden.eden_emulator}/org.yuzu.yuzu_emu.activities.EmulationActivity
