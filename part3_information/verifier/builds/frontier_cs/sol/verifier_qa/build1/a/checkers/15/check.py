import sys,math

def score(inp,out):
    a=list(map(int,open(inp).read().split()));n=a[0];p=a[1:]
    data=open(out,'rb').read(100_001)
    if len(data)>100_000:return 0
    raw=data.split()
    try:t=[int(z) for z in raw]
    except ValueError:return 0
    if not t:return 0
    m=t[0]
    if not 0<=m<=4*n or len(t)!=1+2*m:return 0
    for i in range(m):
        x,y=t[1+2*i:3+2*i]
        if x<1 or y<1 or x+y>=n:return 0
        p=p[n-y:]+p[x:n-y]+p[:x]
    target=list(range(1,n+1))
    if n==3:
        orig=a[1:];swap=[orig[2],orig[1],orig[0]]
        target=min(orig,swap)
    if p!=target:return 0
    if m==0:return 100
    low=60*max(0,(4*n-m)/(2*n-1))
    return low if low<=60 else min(100,60+math.log((2*n+1)/m))

try:p=score(sys.argv[1],sys.argv[2])
except Exception:p=0
print('POINTS',p)
