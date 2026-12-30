#!/usr/bin/env python3
import sys,math
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
with open(sys.argv[1]) as f: n,q=map(int,f.readline().split()); a=list(map(int,f.readline().split())); req=[tuple(map(int,line.split())) for line in f]
tokens=exact_numbers(sys.argv[2],100000000)
if not tokens: reject("empty")
cnt=integer(tokens[0],n,2200000)
if len(tokens)!=1+2*(cnt-n)+q: reject("token count mismatch")
sets=[{a[i-1]} for i in range(1,n+1)]
for op in range(cnt-n):
    u,v=integer(tokens[1+2*op],1,cnt),integer(tokens[2+2*op],1,cnt)
    if u >= n+1+op or v >= n+1+op: reject("future set")
    if min(sets[v-1]) <= max(sets[u-1]): reject("invalid merge")
    sets.append(sets[u-1] | sets[v-1])
pos=1+2*(cnt-n)
for i,(l,r) in enumerate(req):
    required={a[j] for j in range(l-1,r)}
    k=integer(tokens[pos+i],1,cnt)
    if sets[k-1] != required: reject("wrong requested set")
pl=100.0*(1-cnt/2200000.0); ref=880000.0
if cnt==0: finish(100.0)
if pl<=60: finish(max(0.0,pl))
finish(min(100.0,60.0+math.log(ref/cnt)))
