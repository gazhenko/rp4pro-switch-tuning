#!/usr/bin/env python3
"""flashcount.py <video.mp4> [...]: counts single-frame brightness dips/spikes (flashing) in a screen recording.
A flash is a frame whose mean luma (ffmpeg signalstats YAVG, 320 px wide) differs by more than 25 from both
neighbours in the same direction. Prints frames, flashes, and flashes per 100 frames."""
import re, subprocess, sys, tempfile, os
for f in sys.argv[1:]:
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, 'y.txt')
        subprocess.run(['ffmpeg', '-v', 'quiet', '-i', f, '-vf',
                        'scale=320:-1,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=' + out,
                        '-f', 'null', '-'], check=False)
        v = [float(m) for m in re.findall(r'YAVG=([0-9.]+)', open(out).read())]
    fl = [i for i in range(1, len(v) - 1)
          if (v[i] - v[i - 1] < -25 and v[i] - v[i + 1] < -25) or (v[i] - v[i - 1] > 25 and v[i] - v[i + 1] > 25)]
    print('%s: %d frames, %d flashes (%.1f per 100 frames)' % (os.path.basename(f), len(v), len(fl), 100 * len(fl) / max(1, len(v))))
