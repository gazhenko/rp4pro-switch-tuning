#!/usr/bin/env bash
# Exercise the camera route and safety checks offline. No connected handheld needed.
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/harness" "$tmp/bin" "$tmp/results" "$tmp/shots"
cp bench_botw_kakariko.sh "$tmp/harness/"
route="$tmp/harness/bench_botw_kakariko.sh"
unset BOTW_ROAD_TURN_SECONDS BOTW_HUD_PYTHON MOCK_GAME MOCK_OWNER
export PATH="$tmp/bin:$PATH" LOG="$tmp/calls" DEVLOCK_OWNER=switch-tuning
cat > "$tmp/bin/adb" <<'MOCK'
#!/usr/bin/env bash
case "$*" in
    *bench.lock*) echo "${MOCK_OWNER:-switch-tuning}:test:0" ;;
    *topResumedActivity*) echo "dev.eden.eden_emulator.rp4/EmulationActivity" ;;
    *eden_log*) echo "Load: Loading (${MOCK_GAME:-01007EF00011E000})" ;;
    *) exit 1 ;;
esac
MOCK
printf '#!/usr/bin/env bash\nexit 0\n' > "$tmp/bin/sleep"
chmod +x "$tmp/bin/adb" "$tmp/bin/sleep"
for cmd in pad shot bench_botw_plateau; do
    echo 'echo "${0##*/} $*" >> "$LOG"' > "$tmp/harness/$cmd.sh"
done

rejected() {
    : > "$LOG"
    if bash "$route" "$@" >/dev/null 2>&1; then
        echo "Unexpectedly accepted $*" >&2
        exit 1
    fi
    test ! -s "$LOG"
}
rejected '../invalid' gate
rejected run invalid
BOTW_ROAD_TURN_SECONDS='1.00 invalid' rejected run road
MOCK_OWNER=other rejected run road
MOCK_GAME=00000000 rejected run road
touch "$tmp/results/bench-repeat-r2-000000.json"
rejected repeat gate
touch "$tmp/shots/partial-turn.png"
rejected partial road

road() {
    : > "$LOG"
    bash "$route" walk road
    diff -u - "$LOG" <<EXPECTED
pad.sh rstick 32000 0 1.35
shot.sh walk-turn 1
pad.sh rstick 32000 0 1.17
shot.sh walk-turn2 1
pad.sh rstick 32000 0 $1
shot.sh walk-turn3 1
bench_botw_plateau.sh walk-r1
bench_botw_plateau.sh walk-r2
EXPECTED
}
road 0.47
BOTW_ROAD_TURN_SECONDS=0.37 road 0.37
: > "$LOG"
bash "$route" walk gate
diff -u - "$LOG" <<'EXPECTED'
shot.sh walk-check10 0.2
bench_botw_plateau.sh walk-r1
bench_botw_plateau.sh walk-r2
EXPECTED
echo 'Kakariko gate, both road turns and input checks passed.'
