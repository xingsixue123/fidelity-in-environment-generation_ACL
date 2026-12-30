import sys,math

def score(inp,out):
    v=list(map(int,open(inp).read().split()));n=v[0];a=v[1:]
    data=open(out,'rb').read(10_000_001)
    if len(data)>10_000_000:return 0
    raw=data.split()
    try:t=[int(z) for z in raw]
    except ValueError:return 0
    if len(t)<2:return 0
    x,T=t[:2]
    if not 1<=x<=n or not 0<=T<=230*n or len(t)!=2+3*T:return 0
    for i in range(T):
        l,r,d=t[2+3*i:5+3*i]
        if not 1<=l<=r<=n or r-l+1!=x or d not in (0,1):return 0
        l-=1
        if d==0:a[l:r]=a[l+1:r]+[a[l]]
        else:a[l:r]=[a[r-1]]+a[l:r-1]
    if a!=list(range(1,n+1)):return 0
    if T==0:return 100
    low=60*max(0,(230*n-T)/(207*n))
    return low if low<=60 else min(100,60+math.log(23*n/T))

try:p=score(sys.argv[1],sys.argv[2])
except Exception:p=0
print('POINTS',p)
