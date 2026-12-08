#!/bin/bash
# kbname.sh [name]: if Eden's software keyboard dialog is up, type a name and submit it. Exit 0 if it was up.
# Landscape 1334x750: focus the dialog's text field, type (the IME goes full-screen), tap the IME's DONE, then
# tap "Submit" in Eden's swkbd dialog.
adb shell dumpsys input_method | grep -q 'mInputShown=true' || exit 1
adb shell input tap 667 358; sleep 1
adb shell input text ${1:-Luna}; sleep 1
adb shell input tap 1256 178; sleep 1.5
adb shell input tap 975 457; sleep 2
