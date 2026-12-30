import sys
sys.path.insert(0,__file__.rsplit('/',2)[0]);from common import *
def run():
    a=ints(sys.argv[1],100000);n=a[0];p=a[1:];o=ints(sys.argv[2],10000000);x,m=o[:2]
    if not 1<=x<=n or not 0<=m<=230*n or len(o)!=2+3*m:raise Bad('shape')
    for i in range(m):
        l,r,d=o[2+3*i:5+3*i]
        if not 1<=l<=r<=n or r-l+1!=x or d not in (0,1):raise Bad('op')
        l-=1
        p[l:r]=p[l+1:r]+p[l:l+1] if d==0 else p[r-1:r]+p[l:r-1]
    if p!=list(range(1,n+1)):raise Bad('not sorted')
    return score_min(m,23*n,lambda v:60*max(0,(230*n-v)/(207*n)))
done(run)
