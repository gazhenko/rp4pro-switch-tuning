#!/bin/bash
# select_mode.sh <3dw|bf> : on the SM3DW+BF mode selector, flip until the wanted mode is shown.
# Detection: average screen colour (BF selector is dark, mean G ~90; 3D World is bright, mean G ~148).
H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d)
for try in 1 2 3; do
  adb exec-out screencap -p > $T/s.png
  sips -s format bmp -z 1 1 $T/s.png --out $T/s.bmp >/dev/null
  G=$(python3 -I -c 'import sys;b=open(sys.argv[1],"rb").read();o=int.from_bytes(b[10:14],"little");print(b[o+1])' $T/s.bmp)
  if [ "$G" -gt 118 ]; then cur=3dw; else cur=bf; fi
  echo "selector: $cur (G=$G)" >&2
  [ "$cur" = "$1" ] && { rm -rf $T; exit 0; }
  bash $H/pad.sh right; sleep 2.5
done
rm -rf $T; echo "could not select $1" >&2; exit 1
