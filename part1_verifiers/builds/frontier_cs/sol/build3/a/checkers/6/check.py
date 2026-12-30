import sys, math

def tokens(path, cap=2000000):
    with open(path, 'rb') as f:
        b=f.read(cap+1)
    if len(b)>cap: raise ValueError('too large')
    return b.split()

def score(k,n):
    low=60*max(0,(6-k/n)/4.5)
    return low if low<=60 else min(100,60+math.log(1.5*n/k))

def main():
    it=iter(map(int,tokens(sys.argv[1]))); t=next(it)
    scenarios=[]
    for _ in range(t):
        n=next(it); m=next(it)
        edges=set()
        for _ in range(m):
            a=next(it); b=next(it)
            edges.add((min(a,b),max(a,b)))
        scenarios.append((n,edges))
    out=tokens(sys.argv[2], 4000000)
    p=0; scores=[]
    def get():
        nonlocal p
        v=int(out[p]); p+=1; return v
    for n,edges in scenarios:
        k=get()
        if not 1<=k<=240: raise ValueError('K')
        q=[get() for _ in range(k)]
        if any(x!=k for x in q): raise ValueError('shape')
        grid=[[get() for _ in range(k)] for _ in range(k)]
        present=set(); observed=set()
        for i,row in enumerate(grid):
            for j,v in enumerate(row):
                if not 1<=v<=n: raise ValueError('color')
                present.add(v)
                for w in ([grid[i-1][j]] if i else [])+([row[j-1]] if j else []):
                    if w!=v:
                        e=(min(v,w),max(v,w))
                        if e not in edges: raise ValueError('extra adjacency')
                        observed.add(e)
        if len(present)!=n or observed!=edges: raise ValueError('missing')
        scores.append(score(k,n))
    if p!=len(out): raise ValueError('extra tokens')
    return sum(scores)/len(scores)

try: print('POINTS',main())
except Exception: print('POINTS 0')
