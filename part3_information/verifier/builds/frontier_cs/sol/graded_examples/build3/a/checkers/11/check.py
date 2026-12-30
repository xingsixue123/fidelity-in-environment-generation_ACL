import sys,os
from collections import deque
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from common import *
def check(inp,out,ref):
    d=open(inp).read().split();n,m=map(int,d[:2]);g=d[2:2+n];sr,sc,er,ec=map(int,d[2+n:2+n+4]);sr-=1;sc-=1;er-=1;ec-=1
    if os.path.getsize(out)>1000010:return 0
    s=open(out,'rb').read().decode('ascii')
    if s.endswith('\n'):s=s[:-1]
    if s=='-1':
        q=deque([(sr,sc)]);seen={(sr,sc)}
        while q:
            x,y=q.popleft()
            for dx,dy in ((0,1),(0,-1),(1,0),(-1,0)):
                X,Y=x+dx,y+dy
                if 0<=X<n and 0<=Y<m and g[X][Y]=='1' and (X,Y) not in seen:seen.add((X,Y));q.append((X,Y))
        return 100 if len(seen)<sum(row.count('1') for row in g) else 0
    if len(s)>1000000 or any(c not in 'LRUD' for c in s) or s!=s[::-1]:return 0
    x,y=sr,sc;seen={(x,y)}
    delta={'L':(0,-1),'R':(0,1),'U':(-1,0),'D':(1,0)}
    for c in s:
        dx,dy=delta[c];X,Y=x+dx,y+dy
        if 0<=X<n and 0<=Y<m and g[X][Y]=='1':x,y=X,Y;seen.add((x,y))
    if (x,y)!=(er,ec) or len(seen)!=sum(row.count('1') for row in g):return 0
    B=12*len(seen)*max(n,m)
    return score_min(len(s),B,lambda x:60*max(0,2-x/B))
main(check)
