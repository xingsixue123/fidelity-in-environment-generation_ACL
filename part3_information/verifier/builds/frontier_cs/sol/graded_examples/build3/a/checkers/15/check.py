import sys,os
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from common import *
def check(inp,out,ref):
    d=list(map(int,open(inp).read().split()));n=d[0];p=d[1:]
    z=tokens(out,100000);m=int(z[0])
    if m<0 or m>4*n or len(z)!=1+2*m:return 0
    for i in range(m):
        x,y=map(int,z[1+2*i:3+2*i])
        if x<=0 or y<=0 or x+y>=n:return 0
        p=p[n-y:]+p[x:n-y]+p[:x]
    if n==3:
        target=min((d[1],d[2],d[3]),(d[3],d[2],d[1]))
    else:target=tuple(range(1,n+1))
    if tuple(p)!=target:return 0
    return score_min(m,2*n+1,lambda x:60*max(0,(4*n-x)/(2*n-1)))
main(check)
