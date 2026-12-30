#!/usr/bin/env python3
import sys
sys.path.insert(0,__file__.rsplit('/',2)[0])
from common import *
def check(inp,out,ref):
    a=Reader(inp);n=a.integer();p=[a.integer() for _ in range(n)];o=Reader(out);m=o.integer()
    if not 0<=m<=4*n:return 0
    for _ in range(m):
        x=o.integer();y=o.integer()
        if x<=0 or y<=0 or x+y>=n:return 0
        p=p[n-y:]+p[x:n-y]+p[:x]
    o.end()
    if p!=list(range(1,n+1)):return 0
    return minscore(m,2*n+1,60*max(0,(4*n-m)/(2*n-1)))
run(check)
