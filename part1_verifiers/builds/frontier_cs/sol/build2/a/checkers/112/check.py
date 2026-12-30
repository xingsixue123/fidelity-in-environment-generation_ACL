#!/usr/bin/env python3
import sys,math
sys.path.insert(0,__file__.rsplit('/',2)[0])
from common import *
def check(inp,out,ref):
    n=int(open(inp).read().strip());o=Reader(out,150000)
    X=float(o.word());pts=[]
    if not math.isfinite(X) or X<0:return 0
    for _ in range(n):
        p=tuple(float(o.word()) for j in range(3))
        if any(not math.isfinite(v) for v in p) or sum(v*v for v in p)>(1+1e-9)**2:return 0
        pts.append(p)
    o.end();d2=min(sum((p[k]-q[k])**2 for k in range(3)) for i,p in enumerate(pts) for q in pts[i+1:]);d=math.sqrt(d2)
    if abs(d-X)>1e-6*max(1.,abs(d),abs(X)):return 0
    R=float(open(ref).read().strip())
    return maxscore(d,R,60*d/R) if R>0 else 0
run(check)
