#!/usr/bin/env python3
"""cmp.py RUN_DIR... : one row per bench_hot JSON in each run dir."""
import json, sys, glob, os
print(f"{'run':38} {'fps':>6} {'p90':>6} {'p95':>6} {'p99':>6} {'max':>6} {'1v%':>6} {'2v':>3} {'3v+':>3} {'AP':>5} {'CPU':>5} {'GPU%':>5}")
for d in sys.argv[1:]:
    for f in sorted(glob.glob(os.path.join(d, 'hot-*.json')), key=os.path.getmtime):
        j = json.load(open(f)); s = j.get('summary', j); hw = s['hw']; c = s['cadence']
        print(f"{s['label'][:38]:38} {s['fps_avg']:6.2f} {s['ft_ms_p90']:6.2f} {s['ft_ms_p95']:6.2f} {s['ft_ms_p99']:6.2f} {s['ft_ms_max']:6.1f} "
              f"{s['ontime_le1v_pct']:6.2f} {c['v2']:3d} {c['v3']+c['v4']+c['v5p']:3d} {hw['ap_temp_c']['avg']:5.1f} {hw['cpu_temp_c']['avg']:5.1f} {hw['gpu_load_pct']['avg']:5.1f}")
