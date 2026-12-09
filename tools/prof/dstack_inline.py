# dstack_inline.py <dstack.txt> <unstripped libyuzu-android.so> [top N]: group PanVK dispatch-stack samples
# (debug.mesa.panvk.rp4.dstack) by the Eden call site, with inlined frames. Needs llvm-readelf/llvm-symbolizer on PATH.
import sys,subprocess,collections,bisect
f,elf=sys.argv[1],sys.argv[2]
maps=[];S=[]
for l in open(f,errors='replace'):
    if l.startswith('M '):
        x=l[2:].split(None,5)
        if len(x)>5 and x[5].strip().endswith('libyuzu-android.so') and 'x' in x[1]:
            lo,hi=(int(a,16) for a in x[0].split('-')); maps.append((lo,hi,int(x[2],16)))
    elif l.startswith('S '):
        x=l.split(); S.append((x[1],[int(a,16) for a in x[2:]]))
out=subprocess.run(['llvm-readelf','-lW',elf],capture_output=True,text=True).stdout
L=[(int(p[1],16),int(p[2],16),int(p[4],16)) for p in (q.split() for q in out.splitlines()) if p and p[0]=='LOAD']
def va(a):
    for lo,hi,off in maps:
        if lo<=a<hi:
            o=a-lo+off
            for po,pv,fs in L:
                if po<=o<po+fs: return pv+o-po
keys=[]
for why,st in S:
    v=[va(a-4) for a in st[1:]]; v=[x for x in v if x]
    keys.append((why,tuple(v[:2])))
addrs=sorted({a for k in keys for a in k[1]})
o=subprocess.run(['llvm-symbolizer','--obj='+elf,'--inlines','--demangle','--output-style=LLVM'],input='\n'.join('0x%x'%a for a in addrs),capture_output=True,text=True).stdout
blocks=o.strip().split('\n\n'); nm={}
for a,b in zip(addrs,blocks):
    ls=b.split('\n'); fr=[]
    for i in range(0,len(ls)-1,2):
        fn=ls[i].split('(')[0][:70]; loc=ls[i+1].split('/')[-1]
        fr.append(fn+' @'+loc)
    nm[a]=' <- '.join(fr[:4])
c=collections.Counter((w,nm.get(k[0],'?') if k else '?') for w,k in keys)
for (w,n),v in c.most_common(int(sys.argv[3]) if len(sys.argv)>3 else 15): print(v,w,n)
