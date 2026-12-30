import sys,math,collections

def main():
    with open(sys.argv[1]) as f:
        n,m=map(int,f.readline().split()); g=[f.readline().strip() for _ in range(n)]
        sr,sc,er,ec=map(int,f.readline().split())
    start=(sr-1,sc-1); end=(er-1,ec-1)
    with open(sys.argv[2],'rb') as f: out=f.read(1000005)
    if len(out)>1000003: return 0
    if out.endswith(b'\r\n'): out=out[:-2]
    elif out.endswith(b'\n'): out=out[:-1]
    if out==b'-1':
        q=collections.deque([start]); seen={start}
        while q:
            i,j=q.popleft()
            for di,dj in ((1,0),(-1,0),(0,1),(0,-1)):
                ni,nj=i+di,j+dj
                if 0<=ni<n and 0<=nj<m and g[ni][nj]=='1' and (ni,nj) not in seen:
                    seen.add((ni,nj)); q.append((ni,nj))
        return 100 if len(seen)<sum(row.count('1') for row in g) else 0
    if len(out)>1000000 or any(c not in b'LRUD' for c in out) or out!=out[::-1]: return 0
    i,j=start; seen={start}
    steps={ord('L'):(0,-1),ord('R'):(0,1),ord('U'):(-1,0),ord('D'):(1,0)}
    for c in out:
        di,dj=steps[c]; ni,nj=i+di,j+dj
        if 0<=ni<n and 0<=nj<m and g[ni][nj]=='1': i,j=ni,nj
        seen.add((i,j))
    if (i,j)!=end or len(seen)!=sum(row.count('1') for row in g): return 0
    x=len(out)
    if not x: return 100
    b=sum(row.count('1') for row in g); B=12*b*max(n,m)
    low=60*max(0,2-x/B)
    return low if low<=60 else min(100,60+math.log(B/x))

try: print('POINTS',main())
except Exception: print('POINTS 0')
