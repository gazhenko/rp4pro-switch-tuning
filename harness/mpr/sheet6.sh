#!/usr/bin/env bash
# sheet6.sh OUT.png IMG1..IMG6 : 3x2 contact sheet (400x225 tiles), brightened.
set -euo pipefail
out=$1; shift; args=(); i=0
for f in "$@"; do args+=(-i "$f"); i=$((i+1)); done
while [ $i -lt 6 ]; do args+=(-f lavfi -i color=black:s=800x450); i=$((i+1)); done
ffmpeg -v error -y "${args[@]}" -filter_complex "\
[0]scale=400:225,eq=brightness=0.12:contrast=1.3[a];[1]scale=400:225,eq=brightness=0.12:contrast=1.3[b];[2]scale=400:225,eq=brightness=0.12:contrast=1.3[c];\
[3]scale=400:225,eq=brightness=0.12:contrast=1.3[d];[4]scale=400:225,eq=brightness=0.12:contrast=1.3[e];[5]scale=400:225,eq=brightness=0.12:contrast=1.3[f];\
[a][b][c][d][e][f]xstack=inputs=6:layout=0_0|400_0|800_0|0_225|400_225|800_225" -frames:v 1 "$out"
