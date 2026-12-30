#!/usr/bin/env python3
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from common import tokens, integer, score_max, main

def check(inp,out,ref):
    n=int(open(inp).read())
    z=tokens(out)
    m=integer(z[0]);low=math.isqrt(n//2)
    if m<low or m>6000 or len(z)!=m+1:return 0
    a=[integer(v) for v in z[1:]]
    if any(v<1 or v>n for v in a) or len(set(a))!=m:return 0
    seen=bytearray(1<<n.bit_length())
    for i in range(m):
        x=a[i]
        for j in range(i):
            v=x^a[j]
            if seen[v]:return 0
            seen[v]=1
    R=int(open(ref).read())
    return score_max(m,R)

if __name__=='__main__':main(check)
