import sys,math
from pathlib import Path

def real(token):
    if len(token)>1000:raise ValueError
    try:return float(token)
    except ValueError:
        if token.lower().startswith((b'0x',b'+0x',b'-0x')):return float.fromhex(token.decode('ascii'))
        raise

def score():
    n=int(Path(sys.argv[1]).read_text())
    raw=Path(sys.argv[2]).read_bytes()
    if len(raw)>400_000:return 0
    t=raw.split()
    if len(t)!=3*n:return 0
    coords=[];rho=1.0
    for i in range(n):
        q=tuple(real(v) for v in t[3*i:3*i+3])
        if any(not math.isfinite(v) or v < -1e-12 or v>1+1e-12 for v in q):return 0
        q=tuple(min(1,max(0,v)) for v in q)
        rho=min(rho,*q,*(1-v for v in q));coords.append(q)
    d2=float('inf')
    for i,(x,y,z) in enumerate(coords):
        for u,v,w in coords[:i]:
            dd=(x-u)**2+(y-v)**2+(z-w)**2
            if dd<d2:d2=dd
    rho=min(rho,0.5*math.sqrt(d2))
    a=Path(sys.argv[3]).read_text().split();B,R=map(float,a[:2])
    if R<=B+1e-15:return 60 if rho+1e-18>=R else 0
    low=60*max(0,(rho-B)/(R-B))
    return low if low<=60 else min(100,60+math.log(rho/R))
try:p=score()
except (OSError,ValueError,OverflowError,IndexError,MemoryError):p=0
print('POINTS',max(0,min(100,p)))
