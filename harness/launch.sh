#!/bin/bash
# launch.sh "<file name>"  -> start Eden on that game. Looks in the SD card's Games/roms/switch first, then the
# internal storage's Games/switch (added 2026-12-08 for the titles copied from the laptop and Nextcloud).
F="$1"; ROOT="2C32-CEEB:Games/roms/switch"
if ! adb shell ls "\"/storage/2C32-CEEB/Games/roms/switch/$F\"" >/dev/null 2>&1; then ROOT="primary:Games/switch"; fi
ENC=$(python3 -I -c 'import sys,urllib.parse as u;print(u.quote(sys.argv[2]+"/"+sys.argv[1],safe=""))' "$F" "$ROOT")
TREE=$(python3 -I -c 'import sys,urllib.parse as u;print(u.quote(sys.argv[1],safe=""))' "$ROOT")
URI="content://com.android.externalstorage.documents/tree/$TREE/document/$ENC"
adb shell am start -a android.intent.action.VIEW -t application/octet-stream -d "\"$URI\"" -n ${EDEN_PKG:-dev.eden.eden_emulator}/org.yuzu.yuzu_emu.activities.EmulationActivity
