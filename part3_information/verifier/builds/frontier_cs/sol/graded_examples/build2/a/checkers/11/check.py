import sys,collections
sys.path.insert(0,__file__.rsplit('/',2)[0]);from common import *
def run():
    t=tokens(sys.argv[1]);n,m=map(int,t[:2]);g=t[2:2+n];sr,sc,er,ec=map(int,t[2+n:6+n]);sr-=1;sc-=1;er-=1;ec-=1
    s=read(sys.argv[2],1_000_100)
    if s.endswith('\n'):s=s[:-1]
    if s=='-1':
        q=collections.deque([(sr,sc)]);seen={(sr,sc)}
        while q:
            r,c=q.popleft()
            for dr,dc in ((0,1),(0,-1),(1,0),(-1,0)):
                v=(r+dr,c+dc)
                if 0<=v[0]<n and 0<=v[1]<m and g[v[0]][v[1]]=='1' and v not in seen:seen.add(v);q.append(v)
        return 100. if len(seen)<sum(row.count('1') for row in g) else 0.
    if len(s)>1_000_000 or any(c not in 'LRUD' for c in s) or s!=s[::-1]:raise Bad('moves')
    r,c=sr,sc;seen={(r,c)};d={'L':(0,-1),'R':(0,1),'U':(-1,0),'D':(1,0)}
    for v in s:
        dr,dc=d[v];rr,cc=r+dr,c+dc
        if 0<=rr<n and 0<=cc<m and g[rr][cc]=='1':r,c=rr,cc;seen.add((r,c))
    if (r,c)!=(er,ec) or len(seen)!=sum(row.count('1') for row in g):raise Bad('walk')
    b=len(seen);B=12*b*max(n,m)
    return score_min(len(s),B,lambda x:60*max(0,2-x/B))
done(run)
