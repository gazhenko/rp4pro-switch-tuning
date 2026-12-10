#!/bin/bash
# pack_demo.sh <input.mp4> <slug> [target_kbps]
# Compresses a raw adb screenrecord MP4 into a shareable (<10 MB for ~35 s) 60 fps CFR H.264 MP4
# with +faststart in demos/<slug>.mp4 for GitHub / Discord / Reddit.
set -euo pipefail
IN="$1"
SLUG="$2"
KBPS="${3:-2050}"
MAXK=$((KBPS + 950))
R=$(cd "$(dirname "$0")/.." && pwd)
OUT="$R/demos/${SLUG}.mp4"
mkdir -p "$R/demos"

if ffmpeg -hide_banner -encoders 2>/dev/null | grep -q h264_videotoolbox; then
  ffmpeg -y -i "$IN" -c:v h264_videotoolbox -profile:v high -pix_fmt yuv420p \
    -b:v "${KBPS}k" -maxrate "${MAXK}k" -r 60 -an -movflags +faststart \
    "$OUT" -loglevel error
else
  ffmpeg -y -i "$IN" -c:v libx264 -preset medium -profile:v high -pix_fmt yuv420p \
    -b:v "${KBPS}k" -maxrate "${MAXK}k" -bufsize "$((KBPS * 2))k" -r 60 -an -movflags +faststart \
    "$OUT" -loglevel error
fi

ls -lh "$OUT"
ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height,avg_frame_rate,bit_rate,duration \
  -of default=noprint_wrappers=1 "$OUT"
