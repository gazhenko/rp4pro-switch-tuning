#!/bin/bash
# ingame.sh: exit 0 if Eden's EmulationActivity is the resumed activity (a game is running), else print why and exit 1.
# Guards benches against a crashed game whose later A presses launch another title from the list.
a=$(adb shell dumpsys activity activities | grep -m1 topResumedActivity)
echo "$a" | grep -q EmulationActivity && exit 0
echo "NOT IN GAME: $a" >&2; exit 1
