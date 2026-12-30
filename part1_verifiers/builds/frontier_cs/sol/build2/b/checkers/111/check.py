import sys, math
from pathlib import Path

def bounded_int(token):
    if len(token)>32:raise ValueError
    return int(token)

def score():
    n=int(Path(sys.argv[1]).read_text())
    raw=Path(sys.argv[2]).read_bytes()
    if len(raw)>1_000_000: return 0
    t=raw.split()
    if not t:return 0
    m=bounded_int(t[0]); need=math.isqrt(n//2)
    if m<need or m>n or len(t)!=m+1 or m*(m-1)//2>=1<<24:return 0
    seen=set(); xs=[]
    for v in t[1:]:
        x=bounded_int(v)
        if x<1 or x>n or x in seen:return 0
        seen.add(x);xs.append(x)
    used=bytearray(1<<24)
    for i,x in enumerate(xs):
        for y in xs[:i]:
            z=x^y
            if used[z]:return 0
            used[z]=1
    ref=Path(sys.argv[3]).read_text().split()
    R=int(ref[0]) if ref else max(1,need)
    low=60*m/R
    return low if low<=60 else min(100,60+math.log(m/R))
try: p=score()
except (OSError,ValueError,OverflowError,IndexError):p=0
print('POINTS',max(0,min(100,p)))
