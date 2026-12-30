import sys
from collections import deque
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import upper, finish


def check(inp,out,ref):
    a=Path(inp).read_text().split()
    n,m=map(int,a[:2]);g=a[2:2+n];sr,sc,er,ec=map(int,a[2+n:2+n+4]);sr-=1;sc-=1;er-=1;ec-=1
    p=Path(out)
    if p.stat().st_size>1000010:return 0
    s=p.read_bytes()
    if s.endswith(b'\r\n'):s=s[:-2]
    elif s.endswith(b'\n'):s=s[:-1]
    if b'\n' in s or b'\r' in s:return 0
    count=sum(row.count('1') for row in g)
    if s==b'-1':
        seen={(sr,sc)};q=deque([(sr,sc)])
        while q:
            x,y=q.popleft()
            for dx,dy in ((0,1),(0,-1),(1,0),(-1,0)):
                nx,ny=x+dx,y+dy
                if 0<=nx<n and 0<=ny<m and g[nx][ny]=='1' and (nx,ny) not in seen:
                    seen.add((nx,ny));q.append((nx,ny))
        return 100 if len(seen)!=count else 0
    if len(s)>1000000 or any(c not in b'LRUD' for c in s) or s!=s[::-1]:return 0
    x,y=sr,sc;seen={(x,y)}
    for c in s:
        dx,dy={76:(0,-1),82:(0,1),85:(-1,0),68:(1,0)}[c]
        nx,ny=x+dx,y+dy
        if 0<=nx<n and 0<=ny<m and g[nx][ny]=='1':x,y=nx,ny
        seen.add((x,y))
    if (x,y)!=(er,ec) or len(seen)!=count:return 0
    b=12*count*max(n,m);L=len(s)
    return upper(L,b,60*max(0,2-L/b))


if __name__=='__main__':finish(check)
