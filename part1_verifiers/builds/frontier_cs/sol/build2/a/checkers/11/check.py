#!/usr/bin/env python3
import sys,collections,math
sys.path.insert(0,__file__.rsplit('/',2)[0])
from common import *
def check(inp,out,ref):
    with open(inp) as f:
        n,m=map(int,f.readline().split());g=[f.readline().strip() for _ in range(n)];sr,sc,er,ec=map(lambda z:int(z)-1,f.readline().split())
    with open(out,'rb') as f:s=f.read(1000003)
    if len(s)>1000002:return 0
    if s.endswith(b'\r\n'):s=s[:-2]
    elif s.endswith(b'\n'):s=s[:-1]
    if s==b'-1':
        q=collections.deque([(sr,sc)]);seen={(sr,sc)}
        while q:
            i,j=q.popleft()
            for di,dj in ((1,0),(-1,0),(0,1),(0,-1)):
                v=(i+di,j+dj)
                if 0<=v[0]<n and 0<=v[1]<m and g[v[0]][v[1]]=='1' and v not in seen:seen.add(v);q.append(v)
        return 100 if len(seen)<sum(r.count('1') for r in g) or (er,ec) not in seen else 0
    if len(s)>1000000 or any(c not in b'LRUD' for c in s) or s!=s[::-1]:return 0
    i,j=sr,sc;seen={(i,j)};dirs={ord('L'):(0,-1),ord('R'):(0,1),ord('U'):(-1,0),ord('D'):(1,0)}
    for c in s:
        di,dj=dirs[c];ii,jj=i+di,j+dj
        if 0<=ii<n and 0<=jj<m and g[ii][jj]=='1':i,j=ii,jj;seen.add((i,j))
    if (i,j)!=(er,ec) or len(seen)!=sum(r.count('1') for r in g):return 0
    B=12*sum(r.count('1') for r in g)*max(n,m)
    return minscore(len(s),B,60*max(0,2-len(s)/B))
run(check)
