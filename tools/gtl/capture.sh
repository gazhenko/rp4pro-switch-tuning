#!/bin/bash
# capture.sh <out_prefix> [secs] [interval_us]: run gtl on Eden for <secs> (default 2), then grab SurfaceFlinger
# present times (last 127 frames) for Eden's SurfaceView. Writes <out_prefix>.bin and <out_prefix>.sf.txt.
P=$(adb shell pidof ${EDEN_PKG:-dev.eden.eden_emulator}); S=${2:-2}
adb shell /data/local/tmp/gtl $P $S /data/local/tmp/gtl.bin ${3:-1000}
L=$(adb shell dumpsys SurfaceFlinger --list | tr -d '\r' | grep "^SurfaceView\[${EDEN_PKG:-dev.eden.eden_emulator}" | grep BLAST | head -1)
adb shell "dumpsys SurfaceFlinger --latency '$L'" > $1.sf.txt
adb pull /data/local/tmp/gtl.bin $1.bin >/dev/null; ls -la $1.bin; wc -l < $1.sf.txt
