#!/bin/bash
# mk8_save.sh verify|restore : the owner's MK8D save (user 64001EDD..., userdata.dat) against the 2026-12-20 backup.
# Grand Prix runs write trophies and records into it, so every run restores the backed-up file afterwards.
BAK=${MK8_OWNER_BAK:-$HOME/Developer/rp4pro-save-backups/mk8d-rp4-20261220-0927-owner}
DEV=/sdcard/Android/data/dev.eden.eden_emulator.rp4/files/nand/user/save/0000000000000000/64001EDDCA690DB69EE9FFCA38C623D2/0100152000022000/userdata.dat
want=$(shasum -a 256 "$BAK/0100152000022000/userdata.dat" | cut -d' ' -f1)
have() { adb shell "sha256sum $DEV" | cut -d' ' -f1 | tr -d '\r'; }
case "$1" in
  verify) [ "$(have)" = "$want" ] && echo "mk8 save: owner file intact" || { echo "mk8 save: differs from backup" >&2; exit 1; } ;;
  # Copy through /data/local/tmp and chmod 660: a file pushed straight in is shell-owned 644, which Eden cannot
  # write, and MK8D then treats the save as new (it opens with "Select a Mii").
  restore) adb shell am force-stop dev.eden.eden_emulator.rp4; adb push "$BAK/0100152000022000/userdata.dat" /data/local/tmp/mk8_userdata.dat >/dev/null
           adb shell "cp /data/local/tmp/mk8_userdata.dat $DEV && chmod 660 $DEV && rm -f /data/local/tmp/mk8_userdata.dat"
           [ "$(have)" = "$want" ] && echo "mk8 save: owner file restored" || { echo "mk8 save: RESTORE FAILED" >&2; exit 1; } ;;
  *) echo "usage: mk8_save.sh verify|restore" >&2; exit 2 ;;
esac
