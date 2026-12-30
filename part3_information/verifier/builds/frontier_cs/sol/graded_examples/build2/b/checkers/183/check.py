#!/usr/bin/env python3
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from common import tokens, integer, score_max, main

def check(inp,out,ref):
    with open(inp,'rb') as f:
        data=f.read().split()
    n=int(data[0]);m=int(data[1])
    z=tokens(out)
    if len(z)!=n:return 0
    v=[integer(t) for t in z]
    if any(x not in (0,1) for x in v):return 0
    for i in range(2,len(data),2):
        if v[int(data[i])-1] and v[int(data[i+1])-1]:return 0
    R=int(open(ref).read())
    return score_max(sum(v),R)

if __name__=='__main__':main(check)
