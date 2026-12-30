#!/usr/bin/env python3
import sys,math
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
with open(sys.argv[1]) as f: n=int(f.readline()); a=list(map(int,f.readline().split()))
tokens=exact_numbers(sys.argv[2],4000000)
if len(tokens)<2: reject("empty")
x=integer(tokens[0],1,n); count=integer(tokens[1],0,230*n)
if len(tokens)!=2+3*count: reject("operation count mismatch")
for i in range(count):
    l,r,d=integer(tokens[2+3*i],1,n),integer(tokens[3+3*i],1,n),integer(tokens[4+3*i],0,1)
    if r-l+1 != x: reject("wrong segment length")
    seg=a[l-1:r]; a[l-1:r]=seg[1:]+seg[:1] if d==0 else seg[-1:]+seg[:-1]
if a != list(range(1,n+1)): reject("not sorted")
T=count; pl=60.0*max(0.0,(230*n-T)/(207*n)); ref=23.0*n
if T==0: finish(100.0)
if pl<=60: finish(max(0.0,pl))
finish(min(100.0,60.0+math.log(ref/T)))
