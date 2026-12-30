#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *
with open(sys.argv[1]) as f: n = int(f.readline()); p = list(map(int, f.readline().split()))
tokens = exact_numbers(sys.argv[2], 4000000)
if not tokens: reject("empty")
count = integer(tokens[0], 0, 4*n)
if len(tokens) != 1+2*count: reject("operation count mismatch")
for i in range(count):
    x = integer(tokens[1+2*i],1,n-2); y = integer(tokens[2+2*i],1,n-1-x)
    p = p[-y:]+p[x:-y]+p[:x]
if p != list(range(1,n+1)): reject("not smallest reachable")
cost=0
q=list(p)
def operation(arr,x,y): return arr[-y:]+arr[x:-y]+arr[:x]
for target in range(1,n-1):
    k=q.index(target)+1
    if k != target:
        if target == 1:
            if k > 2: q=operation(q,1,n-k+1)
            else:
                q=operation(q,1,n-2); q=operation(q,1,2)
        else:
            prefix=target-1
            if k < n: q=operation(q,prefix,1); q=operation(q,k-target+1,prefix)
            else: q=operation(q,prefix,2); q=operation(q,1,prefix)
        cost += 1
if q != list(range(1,n+1)): reject("internal feasibility error")
lower = 60.0*max(0.0,(4*n-cost)/(2*n-1))
finish(lower if lower <= 60 else min(100.0,60.0+__import__("math").log((2*n+1)/max(1,cost))))
