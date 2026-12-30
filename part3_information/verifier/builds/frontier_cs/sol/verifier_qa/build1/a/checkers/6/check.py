import sys, math

def score(inp, out):
    a=list(map(int,open(inp).read().split()))
    n,m=a[1:3]
    edges={tuple(sorted((a[i],a[i+1]))) for i in range(3,3+2*m,2)}
    data=open(out,'rb').read(2_000_001)
    if len(data)>2_000_000:return 0
    t=data.split()
    if not t: return 0
    try: v=[int(z) for z in t]
    except ValueError: return 0
    k=v[0]
    if not 1<=k<=240 or len(v)!=1+k+k*k or any(z!=k for z in v[1:1+k]): return 0
    grid=[v[1+k+i*k:1+k+(i+1)*k] for i in range(k)]
    if any(not 1<=z<=n for row in grid for z in row): return 0
    if len(set(z for row in grid for z in row))!=n:return 0
    seen=set()
    for i in range(k):
        for j in range(k):
            for di,dj in ((1,0),(0,1)):
                if i+di<k and j+dj<k and grid[i][j]!=grid[i+di][j+dj]:
                    e=tuple(sorted((grid[i][j],grid[i+di][j+dj])))
                    if e not in edges:return 0
                    seen.add(e)
    if seen!=edges:return 0
    low=60*max(0,(6-k/n)/4.5)
    return low if low<=60 else min(100,60+math.log(1.5*n/k))

try: p=score(sys.argv[1],sys.argv[2])
except Exception: p=0
print('POINTS',p)
