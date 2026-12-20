#!/bin/bash
# mk8_nav.sh OUTDIR : launch MK8D in Eden RP4 and start a Grand Prix: CC_ROW (2 = 150cc) and CUP (0-11, cups in
# reading order of the 6x2 grid; 3 = Special). Returns 0 once the first race's coin and lap counters show.
# A fresh boot opens the cup grid on the Mushroom Cup, so the cup is reached with fixed D-pad moves; the
# "Start Grand Prix?" prompt is saved as OUTDIR/cup-prompt.png to confirm which cup started.
K="$(cd "$(dirname "$0")" && pwd)"; OUT=${1:?outdir}; PKG=dev.eden.eden_emulator.rp4
H="$(cd "$K/.." && pwd)"
CC_ROW=${CC_ROW:-2}; CUP=${CUP:-3}; IN=$K/../mpr/in.sh
GAME="Mario Kart 8 Deluxe [0100152000022000][v0].nsp"
row() { adb exec-out screencap | python3 -I "$K/../menu_row.py" "$@" 2>/dev/null; }
hud() { adb exec-out screencap | python3 -I "$K/../mk8d_hud.py" "$1"; }
shot() { adb exec-out screencap -p > "$OUT/$1.png"; sips -Z 800 "$OUT/$1.png" >/dev/null; }
select_row() {  # target x y...
  local t=$1 c i; shift
  for i in $(seq 1 12); do
    c=$(row "$@"); [ "$c" = "$t" ] && return 0
    if [ "$c" -gt "$t" ] 2>/dev/null; then "$IN" hat:0:-1 w:0.15 hat:0:0; elif [ "$c" -ge 0 ] 2>/dev/null; then "$IN" hat:0:1 w:0.15 hat:0:0; fi
    sleep 0.8
  done
  shot "fail-row$t"; echo "mk8_nav: row $t not reached" >&2; return 1
}
mkdir -p "$OUT"
adb shell input keyevent WAKEUP; adb shell wm dismiss-keyguard
adb shell am force-stop dev.eden.eden_emulator; adb shell am force-stop $PKG; sleep 2
adb shell monkey -p $PKG -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; sleep 12
EDEN_PKG=$PKG bash "$H/launch.sh" "$GAME" >/dev/null; sleep "${BOOT_S:-40}"
seen=0; tries=0
for _ in $(seq 1 30); do   # title: L+R until the main menu shows Single Player highlighted twice
  if [ "$(row 300 86 157 227 297)" = 0 ]; then seen=$((seen+1)); [ $seen -ge 2 ] && break; sleep 1
  else
    seen=0; tries=$((tries+1))
    # Every third miss press B instead: L+R on the main menu opens side screens (the Mii picker).
    if [ $((tries % 3)) = 0 ]; then "$IN" p:b:0.2; else "$IN" d:l d:r w:0.3 u:l u:r; fi; sleep 5
  fi
done
[ $seen -ge 2 ] || { shot fail-title; echo "mk8_nav: main menu not reached" >&2; exit 2; }
"$IN" p:a:0.2; sleep 5
select_row 0 310 107 173 238 303 || exit 2      # Grand Prix
"$IN" p:a:0.2; sleep 4
select_row "$CC_ROW" 260 75 146 212 277 343 || exit 2
"$IN" p:a:0.2; sleep 4                            # class -> character
"$IN" p:a:0.2; sleep 3                            # character -> kart body
"$IN" p:a:0.2; sleep 2; "$IN" p:a:0.2; sleep 2; "$IN" p:a:0.2; sleep 4   # body, tires, glider -> cups
shot cup-grid
col=$((CUP % 6)); r=$((CUP / 6)); toks=()
for _ in $(seq 1 $col); do toks+=(hat:1:0 w:0.15 hat:0:0 w:0.45); done
for _ in $(seq 1 $r); do toks+=(hat:0:1 w:0.15 hat:0:0 w:0.45); done
[ ${#toks[@]} -gt 0 ] && "$IN" "${toks[@]}"; sleep 1
"$IN" p:a:0.2; sleep 3
hud prompt || { shot fail-prompt; echo "mk8_nav: Start Grand Prix prompt not found" >&2; exit 2; }
shot cup-prompt
"$IN" p:a:0.2; sleep 8
for _ in $(seq 1 45); do hud race && { shot race1; exit 0; }; sleep 1; done
shot fail-race; echo "mk8_nav: race HUD not found" >&2; exit 2
