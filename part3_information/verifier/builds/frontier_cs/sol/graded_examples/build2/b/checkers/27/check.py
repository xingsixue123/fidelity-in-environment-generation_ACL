#!/usr/bin/env python3
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from common import tokens, integer, main

def check(inp, out, ref):
    n,m=map(int,open(inp).read().split())
    z=tokens(out)
    k=integer(z[0])
    if k<0 or k>n*m or len(z)!=1+2*k: return 0
    short=min(n,m)
    rows=[0]*short
    for i in range(k):
        r=integer(z[1+2*i]);c=integer(z[2+2*i])
        if not (1<=r<=n and 1<=c<=m): return 0
        a,b=(r-1,c-1) if n<=m else (c-1,r-1)
        bit=1<<b
        if rows[a]&bit:return 0
        rows[a]|=bit
    for i in range(short):
        for j in range(i):
            v=rows[i]&rows[j]
            if v&(v-1):return 0
    U=math.floor(min(n*math.sqrt(m)+m,m*math.sqrt(n)+n,n*m))
    a=.9*U
    L=100*min(1,k/(1.5*U))
    return L if L<=60 else min(100,60+math.log(k/a))

if __name__=='__main__':main(check)
