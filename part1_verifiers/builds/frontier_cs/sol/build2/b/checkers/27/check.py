import sys,math
from pathlib import Path

def bounded_int(token):
    if len(token)>32:raise ValueError
    return int(token)

def score():
    n,m=map(int,Path(sys.argv[1]).read_text().split())
    raw=Path(sys.argv[2]).read_bytes()
    if len(raw)>3_000_000:return 0
    t=raw.split()
    if not t:return 0
    k=bounded_int(t[0])
    if not 0<=k<=n*m or len(t)!=1+2*k:return 0
    rows=[[] for _ in range(n+1)];cols=[[] for _ in range(m+1)];cells=set()
    for i in range(k):
        r=bounded_int(t[1+2*i]);c=bounded_int(t[2+2*i])
        if not 1<=r<=n or not 1<=c<=m or (r,c) in cells:return 0
        cells.add((r,c));rows[r].append(c);cols[c].append(r)
    if sum(len(row)*(len(row)-1) for row in cols)<sum(len(row)*(len(row)-1) for row in rows):rows=cols
    pairs=set()
    for row in rows:
        for i,c in enumerate(row):
            for d in row[:i]:
                pair=(min(c,d),max(c,d))
                if pair in pairs:return 0
                pairs.add(pair)
    U=math.floor(min(n*math.sqrt(m)+m,m*math.sqrt(n)+n,n*m))
    low=100*min(1,k/(1.5*U))
    return low if low<=60 else min(100,60+math.log(k/(0.9*U)))
try:p=score()
except (OSError,ValueError,OverflowError,IndexError,MemoryError):p=0
print('POINTS',max(0,min(100,p)))
