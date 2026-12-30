#!/usr/bin/env python3
import bisect, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from common import tokens, integer, main

def check(inp,out,ref):
    data=list(map(int,open(inp,'rb').read().split()))
    n,x=data[:2];a=data[2:]
    z=tokens(out)
    if len(z)!=31:return 0
    claimed=integer(z[0])
    if not 1<=claimed<=n:return 0
    delta=[0]*(n+1)
    for i in range(10):
        l,r,d=map(integer,z[1+3*i:4+3*i])
        if not 1<=l<=r<=n or not -x<=d<=x:return 0
        delta[l-1]+=d;delta[r]-=d
    tails=[];add=0
    for i,v in enumerate(a):
        add+=delta[i]
        y=v+add
        p=bisect.bisect_left(tails,y)
        if p==len(tails):tails.append(y)
        else:tails[p]=y
    if claimed!=len(tails):return 0
    low=100*claimed/n
    return low if low<=60 else min(100,60+__import__('math').log(claimed/(.6*n)))

if __name__=='__main__':main(check)
