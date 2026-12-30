import sys
sys.path.insert(0,__file__.rsplit('/',2)[0]);from common import *
def run():
    a=ints(sys.argv[1],100000);n=a[0];p=a[1:];o=ints(sys.argv[2],1000000);m=o[0]
    if m<0 or m>4*n or len(o)!=1+2*m:raise Bad('shape')
    for i in range(m):
        x,y=o[1+2*i:3+2*i]
        if x<1 or y<1 or x+y>=n:raise Bad('operation')
        p=p[-y:]+p[x:-y]+p[:x]
    if n==3:
        orig=a[1:];alt=[orig[2],orig[1],orig[0]]
        if p!=min(orig,alt):raise Bad('not optimal')
    elif p!=list(range(1,n+1)):raise Bad('not sorted')
    return score_min(m,2*n+1,lambda x:60*max(0,(4*n-x)/(2*n-1)))
done(run)
