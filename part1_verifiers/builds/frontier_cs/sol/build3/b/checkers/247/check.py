import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import Invalid, tokens, integer, answer


def check(inp,out,ref):
    data=list(map(int,Path(inp).read_bytes().split()))
    n=data[0]
    a=data[1:n+1]
    original=a.copy()
    b=data[n+1:2*n+1]
    t=tokens(out,8_000_000)
    if not t: raise Invalid()
    # For n>=3 these affine pair transpositions generate all integer
    # vectors of a fixed sum. For n=2 there is only one involution.
    possible = sum(a)==sum(b) if n>=3 else (a==b or [a[1]-1,a[0]+1]==b)
    if t[0]==b'No':
        if len(t)!=1 or possible: raise Invalid()
        return 100
    if t[0]!=b'Yes' or not possible or len(t)<2: raise Invalid()
    count=integer(t[1])
    if count<0 or len(t)!=2+2*count: raise Invalid()
    for k in range(count):
        i=integer(t[2+2*k])-1;j=integer(t[3+2*k])-1
        if not 0<=i<j<n: raise Invalid()
        a[i],a[j]=a[j]-1,a[i]+1
    if a!=b: raise Invalid()
    if count==0: return 100
    rt=tokens(ref,4_000_000)
    if not rt: raise Invalid()
    baseline=integer(rt[0])
    if baseline<0 or len(rt)!=1+2*baseline: raise Invalid()
    witness=original
    for k in range(baseline):
        i=integer(rt[1+2*k])-1;j=integer(rt[2+2*k])-1
        if not 0<=i<j<n: raise Invalid()
        witness[i],witness[j]=witness[j]-1,witness[i]+1
    if witness!=b: raise Invalid()
    if baseline==0: return 0
    if baseline<0: raise Invalid()
    low=60*max(0,(2*baseline-count)/baseline)
    return low if low<=60 else min(100,60+math.log(baseline/count))


if __name__=='__main__': answer(check)
