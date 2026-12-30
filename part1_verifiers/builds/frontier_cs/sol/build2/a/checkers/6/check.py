#!/usr/bin/env python3
import sys
sys.path.insert(0,__file__.rsplit('/',2)[0])
from common import *
def check(inp,out,ref):
    a=Reader(inp);o=Reader(out);T=a.integer();scores=[]
    for _ in range(T):
        n=a.integer();m=a.integer();edges=set()
        for i in range(m):
            u=a.integer();v=a.integer();edges.add((min(u,v),max(u,v)))
        k=o.integer()
        if not 1<=k<=240:return 0
        lengths=[o.integer() for i in range(k)]
        if any(t!=k for t in lengths):return 0
        grid=[[o.integer() for j in range(k)] for i in range(k)]
        if any(not 1<=c<=n for row in grid for c in row):return 0
        seen=set(c for row in grid for c in row);got=set()
        for i in range(k):
            for j in range(k):
                u=grid[i][j]
                for di,dj in ((1,0),(0,1)):
                    if i+di<k and j+dj<k:
                        v=grid[i+di][j+dj]
                        if u!=v:got.add((min(u,v),max(u,v)))
        if len(seen)!=n or got!=edges:return 0
        scores.append(minscore(k,1.5*n,60*max(0,(6-k/n)/4.5)))
    o.end();return sum(scores)/T
run(check)
