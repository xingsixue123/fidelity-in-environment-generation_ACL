import sys
from collections import deque
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import finish, lower_min


def check(inp, out, ref):
    with open(inp) as f:
        n,m = map(int,f.readline().split())
        maze = [f.readline().strip() for _ in range(n)]
        sr,sc,er,ec = map(int,f.readline().split())
    sr -= 1; sc -= 1; er -= 1; ec -= 1
    b = sum(row.count('1') for row in maze)
    with open(out,'rb') as f:
        data = f.read(1_000_100)
    if len(data) > 1_000_099:
        return 0
    lines = data.replace(b'\r\n',b'\n').split(b'\n')
    if any(line for line in lines[1:]):
        return 0
    s = lines[0]
    if s == b'-1':
        todo = deque([(sr,sc)])
        seen = {(sr,sc)}
        while todo:
            r,c = todo.popleft()
            for dr,dc in ((-1,0),(1,0),(0,-1),(0,1)):
                nr,nc = r+dr,c+dc
                if 0<=nr<n and 0<=nc<m and maze[nr][nc]=='1' and (nr,nc) not in seen:
                    seen.add((nr,nc)); todo.append((nr,nc))
        return 100 if len(seen)<b or (er,ec) not in seen else 0
    if len(s)>1_000_000 or s!=s[::-1]:
        return 0
    r,c = sr,sc
    seen = {(r,c)}
    moves = {ord('L'):(0,-1),ord('R'):(0,1),ord('U'):(-1,0),ord('D'):(1,0)}
    for ch in s:
        dr,dc = moves.get(ch,(0,0))
        nr,nc = r+dr,c+dc
        if 0<=nr<n and 0<=nc<m and maze[nr][nc]=='1':
            r,c = nr,nc
        seen.add((r,c))
    if (r,c)!=(er,ec) or len(seen)!=b:
        return 0
    baseline = 12*b*max(n,m)
    return lower_min(len(s), baseline, lambda x:60*max(0,2-x/baseline))


finish(check)
