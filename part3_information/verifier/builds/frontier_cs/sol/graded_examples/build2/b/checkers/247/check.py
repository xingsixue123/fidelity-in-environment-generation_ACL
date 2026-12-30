#!/usr/bin/env python3
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from common import tokens, integer, main

def check(inp,out,ref):
    a=list(map(int,open(inp).read().split()));n=a[0];src=a[1:n+1];dst=a[n+1:]
    z=tokens(out)
    if not z:return 0
    if n==2:
        possible=dst==src or dst==[src[1]-1,src[0]+1]
    else:
        possible=sum(src)==sum(dst)
    if z[0]==b'No':return 100 if not possible and len(z)==1 else 0
    if z[0]!=b'Yes' or not possible or len(z)<2:return 0
    m=integer(z[1]);
    if m<0 or m>1_000_000 or len(z)!=2+2*m:return 0
    for h in range(m):
        i=integer(z[2+2*h])-1;j=integer(z[3+2*h])-1
        if not 0<=i<j<n:return 0
        src[i],src[j]=src[j]-1,src[i]+1
    if src!=dst:return 0
    R=int(open(ref).read())
    if m==0:return 100
    if R==0:return 0
    low=60*max(0,2-m/R)
    return low if low<=60 else min(100,60+math.log(R/m))

if __name__=='__main__':main(check)
