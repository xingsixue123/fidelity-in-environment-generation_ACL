import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import Invalid, tokens, integer, answer


def check(inp,out,ref):
    data=list(map(int,Path(inp).read_bytes().split()))
    n=data[0]
    perm=data[1:n+1]
    m=data[n+1]
    jerry=data[n+2:]
    t=tokens(out)
    if not t: raise Invalid()
    rounds=integer(t[0])
    if not 0<=rounds<=m or len(t)!=2*rounds+2: raise Invalid()
    dist=0
    for k in range(rounds):
        x,y=jerry[2*k:2*k+2]
        perm[x],perm[y]=perm[y],perm[x]
        u=integer(t[2*k+1]);v=integer(t[2*k+2])
        if not (0<=u<n and 0<=v<n): raise Invalid()
        perm[u],perm[v]=perm[v],perm[u]
        dist+=abs(u-v)
    if any(i!=v for i,v in enumerate(perm)): raise Invalid()
    value=rounds*dist
    if integer(t[-1])!=value: raise Invalid()
    if value==0: return 100
    B,H=map(integer,tokens(ref,100)[:2])
    if H<=0 or B<=H: raise Invalid()
    low=60*max(0,(B-value)/(B-H))
    return low if low<=60 else min(100,60+math.log(H/value))


if __name__=='__main__': answer(check)
