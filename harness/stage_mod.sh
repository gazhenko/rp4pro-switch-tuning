#!/bin/bash
# stage_mod.sh <modname> <Stage> [<member-glob>::<param>=<value> ...]
# Builds a patched (update 1.1.0) romfs/StageData/<Stage>.szs in the panvk-build container (game files never leave the
# container/device) and installs it as the only active Eden mod for SM3DW+BF (KEEP=1: keep other mods). No edits => remove all mods.
set -e; M=$1; ST=$2; shift 2
L=/sdcard/Android/data/dev.eden.eden_emulator/files/load/010028600EBDA000
if [ -z "$KEEP" ]; then adb shell "rm -rf $L/*"; else adb shell "rm -rf $L/$M"; fi
[ $# -eq 0 ] && { echo "mods cleared"; exit 0; }
docker exec -w /work/re panvk-build python3 patchszs.py uromfs/StageData/$ST.szs /tmp/$ST.szs "$@" | tail -4
T=$(mktemp -d); docker cp panvk-build:/tmp/$ST.szs $T/$ST.szs
adb shell "mkdir -p $L/$M/romfs/StageData" && adb push $T/$ST.szs $L/$M/romfs/StageData/ >/dev/null && rm -rf $T
adb shell "chmod -R 775 $L; ls -la $L/$M/romfs/StageData" | tail -1
