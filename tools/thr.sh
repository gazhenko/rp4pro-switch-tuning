#!/bin/bash
# thr.sh <pkg> <secs> <outdir>: per-thread CPU % over <secs> seconds
P=$(adb shell pidof $1)
adb shell "cd /proc/$P/task; for t in *; do echo \$t \$(cut -d' ' -f14,15 \$t/stat) \$(cat \$t/comm); done > /sdcard/s0.txt; sleep $2; for t in *; do echo \$t \$(cut -d' ' -f14,15 \$t/stat) \$(cat \$t/comm); done > /sdcard/s1.txt"
adb pull /sdcard/s0.txt $3/ >/dev/null; adb pull /sdcard/s1.txt $3/ >/dev/null
python3 -I -c "
import sys
d,s=sys.argv[1],float(sys.argv[2])
def rd(f):
    r={}
    for l in open(f):
        p=l.split(None,3)
        if len(p)==4: r[p[0]]=(int(p[1])+int(p[2]),p[3].strip())
    return r
a=rd(d+'/s0.txt'); b=rd(d+'/s1.txt')
for j,t,n in sorted(((b[t][0]-a[t][0])/s,t,b[t][1]) for t in b if t in a)[::-1][:14]: print(f'{j:6.1f}%  {t} {n}')
" $3 $2
