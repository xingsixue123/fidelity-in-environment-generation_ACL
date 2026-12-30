import sys, math
from collections import deque

def score(inp,out):
    a=open(inp).read().split(); n=int(a[0]);m=int(a[1]);g=a[2:2+n]
    sr,sc,er,ec=map(int,a[2+n:2+n+4]);sr-=1;sc-=1;er-=1;ec-=1
    data=open(out,'rb').read(1_000_100)
    if len(data)>1_000_050:return 0
    lines=data.split(b'\n'); s=lines[0].removesuffix(b'\r')
    if any(x.strip() for x in lines[1:]):return 0
    blank={(i,j) for i in range(n) for j in range(m) if g[i][j]=='1'}
    if s==b'-1':
        seen={(sr,sc)};q=deque(seen)
        while q:
            i,j=q.popleft()
            for di,dj in ((1,0),(-1,0),(0,1),(0,-1)):
                v=(i+di,j+dj)
                if v in blank and v not in seen:seen.add(v);q.append(v)
        return 100 if seen!=blank else 0
    if len(s)>1_000_000 or s!=s[::-1]:return 0
    pos=(sr,sc);seen={pos}
    ds={ord('L'):(0,-1),ord('R'):(0,1),ord('U'):(-1,0),ord('D'):(1,0)}
    for c in s:
        di,dj=ds.get(c,(0,0));v=(pos[0]+di,pos[1]+dj)
        if v in blank:pos=v;seen.add(v)
    if pos!=(er,ec) or seen!=blank:return 0
    x=len(s);B=12*len(blank)*max(n,m)
    if x==0:return 100
    low=60*max(0,2-x/B)
    return low if low<=60 else min(100,60+math.log(B/x))

try:p=score(sys.argv[1],sys.argv[2])
except Exception:p=0
print('POINTS',p)
