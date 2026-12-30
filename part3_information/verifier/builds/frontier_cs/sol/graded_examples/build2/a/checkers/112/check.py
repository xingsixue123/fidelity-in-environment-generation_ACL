import sys,math
sys.path.insert(0,__file__.rsplit('/',2)[0]);from common import *
def run():
    n=int(tokens(sys.argv[1])[0]);z=tokens(sys.argv[2],100000);R=float(tokens(sys.argv[3])[0]);
    if len(z)!=1+3*n:raise Bad('shape')
    p=list(map(float,z));X=p[0]
    if not all(map(math.isfinite,p)) or X<0 or R<=0:raise Bad('nonfinite')
    pts=[p[i:i+3] for i in range(1,len(p),3)]
    if any(sum(v*v for v in u)>(1+1e-9)**2 for u in pts):raise Bad('sphere')
    mind=min(math.sqrt(sum((u[d]-v[d])**2 for d in range(3))) for i,u in enumerate(pts) for v in pts[i+1:])
    if abs(X-mind)>max(1e-6,1e-6*abs(mind)):raise Bad('claim')
    L=60*X/R
    return L if L<=60 else min(100,60+math.log(X/R))
done(run)
