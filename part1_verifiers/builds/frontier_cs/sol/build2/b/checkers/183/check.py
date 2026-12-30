import sys,math
from pathlib import Path

def bounded_int(token):
    if len(token)>32:raise ValueError
    return int(token)

def score():
    a=list(map(int,Path(sys.argv[1]).read_bytes().split()))
    n,m=a[:2]
    raw=Path(sys.argv[2]).read_bytes()
    if len(raw)>200_000:return 0
    lines=raw.splitlines()
    if len(lines)!=n:return 0
    chosen=bytearray(n+1);k=0
    for i,line in enumerate(lines,1):
        v=line.split()
        if len(v)!=1:return 0
        x=bounded_int(v[0])
        if x not in (0,1):return 0
        if x==1:chosen[i]=1;k+=1
    for i in range(2,len(a),2):
        if chosen[a[i]] and chosen[a[i+1]]:return 0
    ref=Path(sys.argv[3]).read_text().split();R=int(ref[0]) if ref else 1
    low=60*k/R
    return low if low<=60 else min(100,60+math.log(k/R))
try:p=score()
except (OSError,ValueError,OverflowError,IndexError):p=0
print('POINTS',max(0,min(100,p)))
