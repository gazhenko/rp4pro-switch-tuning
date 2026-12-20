#!/usr/bin/env bash
# heat with the Morph Ball circle (same as spot_rce loop), assuming Samus is already in the ball in the room
W="$(cd "$(dirname "$0")" && pwd)"
case $1 in enter|leave) : ;; loop) bash $W/spot_rce.sh loop "${2:-20}" ;; esac
