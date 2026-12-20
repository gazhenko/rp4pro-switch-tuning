#!/usr/bin/env bash
# mpr_save.sh verify-owner | push-bench | restore-owner | snapshot <dir>
# Metroid Prime Remastered keeps all three slots in one save.bin. The owner's file
# (slot 1 Tallon Overworld, slots 2-3 empty) is backed up in OWNER_BAK; the bench
# file (owner's slot 1 untouched + a Frigate save-station game in slot 2) in BENCH_BAK.
set -euo pipefail
PKG=dev.eden.eden_emulator.rp4
TID=010012101468C000
DEV_SAVE=/sdcard/Android/data/$PKG/files/nand/user/save/0000000000000000/64001EDDCA690DB69EE9FFCA38C623D2/$TID
OWNER_BAK=${OWNER_BAK:-$HOME/Developer/rp4pro-save-backups/mpr-rp4-20261219-2030-owner}
BENCH_BAK=${BENCH_BAK:-$HOME/Developer/rp4pro-save-backups/mpr-rp4-20261220-frigate-bench}

dev_hash() { adb shell "sha256sum '$DEV_SAVE/save.bin'" | tr -d '\r' | awk '{print $1}'; }
ref_hash() { awk '{print $1}' "$1/save.sha256"; }
running() { [ -n "$(adb shell pidof $PKG | tr -d '\r')" ]; }

push() {
    local src=$1
    running && { echo "refusing: $PKG is running" >&2; exit 3; }
    adb push "$src/$TID/save.bin" /data/local/tmp/mpr_save.bin >/dev/null
    adb shell "cp /data/local/tmp/mpr_save.bin '$DEV_SAVE/save.bin' && chmod 660 '$DEV_SAVE/save.bin' && rm -f /data/local/tmp/mpr_save.bin"
    [ "$(dev_hash)" = "$(ref_hash "$src")" ] || { echo "push verify FAILED for $src" >&2; exit 4; }
}

case "${1:-}" in
    verify-owner)
        [ "$(dev_hash)" = "$(ref_hash "$OWNER_BAK")" ] && echo "[mpr-save] owner save.bin verified" ||
            { echo "[mpr-save] owner save.bin MISMATCH (device $(dev_hash))" >&2; exit 1; } ;;
    push-bench)
        push "$BENCH_BAK"; echo "[mpr-save] bench save.bin pushed and verified" ;;
    restore-owner)
        push "$OWNER_BAK"; echo "[mpr-save] owner save.bin restored and verified" ;;
    snapshot)
        d=${2:?dir}; mkdir -p "$d/$TID"
        adb pull "$DEV_SAVE/save.bin" "$d/$TID/save.bin" >/dev/null
        adb shell "cd '$DEV_SAVE' && sha256sum ./save.bin" | tr -d '\r' > "$d/save.sha256"
        [ "$(shasum -a 256 "$d/$TID/save.bin" | awk '{print $1}')" = "$(ref_hash "$d")" ] && echo "[mpr-save] snapshot -> $d" ;;
    *) echo "usage: $0 verify-owner|push-bench|restore-owner|snapshot DIR" >&2; exit 2 ;;
esac
