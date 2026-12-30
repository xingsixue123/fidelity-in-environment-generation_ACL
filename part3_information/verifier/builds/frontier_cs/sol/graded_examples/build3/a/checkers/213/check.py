import sys,os
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from common import *
def check(inp,out,ref):
    d=list(map(int,open(inp).read().split()));n=d[0];p=d[1:]
    z=tokens(out,7000000);x=int(z[0]);m=int(z[1])
    if not 1<=x<=n or not 0<=m<=230*n or len(z)!=2+3*m:return 0
    for i in range(m):
        l,r,dir=map(int,z[2+3*i:5+3*i]);l-=1;r-=1
        if not(0<=l<=r<n and r-l+1==x and dir in (0,1)):return 0
        if dir==0:p[l:r+1]=p[l+1:r+1]+p[l:l+1]
        else:p[l:r+1]=p[r:r+1]+p[l:r]
    if p!=list(range(1,n+1)):return 0
    return score_min(m,23*n,lambda t:60*max(0,(230*n-t)/(207*n)))
main(check)
