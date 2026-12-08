#!/bin/bash
# kbname.sh [name]: if Eden's software keyboard is up, type a name and submit it. Exit 0 if it was up.
adb shell dumpsys input_method | grep -q 'mInputShown=true' || exit 1
adb shell input text ${1:-Luna}; sleep 0.5; adb shell input keyevent 66; sleep 2
adb shell input tap 975 457; sleep 2   # "Submit" in Eden's swkbd dialog (landscape 1334x750)
