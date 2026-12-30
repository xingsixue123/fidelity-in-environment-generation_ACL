import sys,math
from pathlib import Path

def bounded_int(token):
    if len(token)>32:raise ValueError
    return int(token)

def score():
    a=list(map(int,Path(sys.argv[1]).read_bytes().split()))
    n=a[0];A=a[1:n+1];B=a[n+1:2*n+1]
    raw=Path(sys.argv[2]).read_bytes()
    if len(raw)>2_000_000:return 0
    t=raw.split()
    if not t:return 0
    possible=sum(A)==sum(B) if n>=3 else (A==B or [A[1]-1,A[0]+1]==B)
    if t[0]==b'No':return 100 if not possible and len(t)==1 else 0
    if t[0]!=b'Yes' or not possible or len(t)<2:return 0
    m=bounded_int(t[1])
    if not 0<=m<=1_000_000 or len(t)!=2+2*m:return 0
    for z in range(m):
        i=bounded_int(t[2+2*z])-1;j=bounded_int(t[3+2*z])-1
        if not 0<=i<j<n:return 0
        A[i],A[j]=A[j]-1,A[i]+1
    if A!=B:return 0
    ref=Path(sys.argv[3]).read_text().split()
    std=int(ref[0]) if ref else max(1,m)
    if m==0:return 100
    if std==0:return 0
    low=60*max(0,(2*std-m)/std)
    return low if low<=60 else min(100,60+math.log(std/m))
try:p=score()
except (OSError,ValueError,OverflowError,IndexError,MemoryError):p=0
print('POINTS',max(0,min(100,p)))
