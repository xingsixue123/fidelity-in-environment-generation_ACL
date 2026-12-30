import sys,math,bisect
from pathlib import Path

def bounded_int(token):
    if len(token)>32:raise ValueError
    return int(token)

def score():
    a=list(map(int,Path(sys.argv[1]).read_bytes().split()))
    n,x=a[:2]
    raw=Path(sys.argv[2]).read_bytes()
    if len(raw)>1000:return 0
    t=list(map(bounded_int,raw.split()))
    if len(t)!=31:return 0
    claimed=t[0]
    if not 1<=claimed<=n:return 0
    diff=[0]*(n+1)
    for i in range(10):
        l,r,d=t[1+3*i:4+3*i]
        if not 1<=l<=r<=n or abs(d)>x:return 0
        diff[l-1]+=d;diff[r]-=d
    add=0;tails=[]
    for i,v in enumerate(a[2:]):
        add+=diff[i];v+=add
        j=bisect.bisect_left(tails,v)
        if j==len(tails):tails.append(v)
        else:tails[j]=v
    length=len(tails)
    if claimed!=length:return 0
    low=100*length/n
    return low if low<=60 else min(100,60+math.log(length/(0.6*n)))
try:p=score()
except (OSError,ValueError,OverflowError,IndexError):p=0
print('POINTS',max(0,min(100,p)))
