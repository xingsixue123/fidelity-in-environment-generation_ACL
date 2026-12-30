import sys, os
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from common import *

def check(inp,out,ref):
    d=list(map(int,open(inp).read().split())); t=d[0]; pos=1
    z=tokens(out); q=0; total=0
    for _ in range(t):
        n,m=d[pos:pos+2];pos+=2
        required={tuple(sorted(d[i:i+2])) for i in range(pos,pos+2*m,2)};pos+=2*m
        k=int(z[q]);q+=1
        if not 1<=k<=240: return 0
        lengths=list(map(int,z[q:q+k]));q+=k
        if len(lengths)!=k or any(x!=k for x in lengths):return 0
        a=list(map(int,z[q:q+k*k]));q+=k*k
        if len(a)!=k*k or set(a)!=set(range(1,n+1)):return 0
        found=set()
        for i in range(k):
            for j in range(k):
                u=a[i*k+j]
                for v in (a[i*k+j+1] if j+1<k else u,a[(i+1)*k+j] if i+1<k else u):
                    if u!=v:
                        e=(min(u,v),max(u,v))
                        if e not in required:return 0
                        found.add(e)
        if found!=required:return 0
        total+=score_min(k,1.5*n,lambda x:60*max(0,(6-x/n)/4.5))
    return total/t if q==len(z) else 0
main(check)
