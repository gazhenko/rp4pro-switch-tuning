#!/usr/bin/env bash
# load_slot2.sh OUTDIR : from Metroid's boot (intro / attract) load save slot 2 (bench save at the Frigate save
# station), driven by screen classification (scr.py) rather than fixed waits.
#   unknown (intro, attract) -> A every 4 s until MAIN MENU is seen
#   mainmenu -> A (PLAY)      slots (slot 1 highlighted) -> d-pad down      slot2 -> A (load)
#   then wait for the combat HUD.  A is never pressed in the slot menu unless slot 2 is highlighted.
# Exit 0 = in game, 3 = timed out (screens saved to OUTDIR). Loading a slot never writes it; the bench never saves.
set -euo pipefail
W="$(cd "$(dirname "$0")" && pwd)"; OUT=${1:?outdir}; IN=$W/in.sh
DEADLINE=$(( $(date +%s) + ${LOAD_TIMEOUT:-240} ))
shot() { adb exec-out screencap -p > "$OUT/$1.png"; sips -Z 800 "$OUT/$1.png" >/dev/null; }
state() { shot _cls; python3 -I "$W/scr.py" "$OUT/_cls.png" | awk '{print $1}'; }
seen_menu=0; loaded=0; n=0
while [ "$(date +%s)" -lt "$DEADLINE" ]; do
    if adb shell dumpsys window | grep mCurrentFocus | grep -q com.rp.settings; then adb shell input tap 998 487; sleep 1; fi
    s=$(state); n=$((n + 1)); echo "[load $n] $s"
    case $s in
        ingame)
            if [ "$loaded" = 1 ]; then sleep 2; shot spawn; echo "[load] in game"; exit 0; fi
            echo "[load] unexpected in-game before slot 2 was chosen" >&2; shot load-unexpected; exit 3 ;;
        mainmenu) seen_menu=1; $IN p:a:0.2 w:2.5 ;;
        slots)    $IN hat:0:1 w:0.15 hat:0:0 w:1.2 ;;
        slot2)    cp "$OUT/_cls.png" "$OUT/slot2-highlight.png"; $IN p:a:0.2 w:8; loaded=1 ;;
        *)        if [ "$seen_menu" = 0 ] && [ "$loaded" = 0 ]; then $IN p:a:0.2 w:4; else sleep 3; fi ;;
    esac
done
shot load-timeout; echo "[load] timed out (last state $s)" >&2; exit 3
