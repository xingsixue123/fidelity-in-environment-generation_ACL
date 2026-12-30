import sys,math

def close(a,b,eps):return abs(a-b)<=eps*max(1,abs(a),abs(b))
def score(inp,out,ref):
    n=int(open(inp).read().strip())
    rdata=open(ref).read().split()
    if not rdata:raise RuntimeError('missing reference')
    R=float(rdata[0])
    if not math.isfinite(R) or R<=0:raise RuntimeError('invalid reference')
    data=open(out,'rb').read(200_001)
    if len(data)>200_000:return 0
    raw=data.split()
    if len(raw)!=1+3*n:return 0
    try:v=[float(z) for z in raw]
    except ValueError:return 0
    if any(not math.isfinite(x) for x in v):return 0
    X=v[0]; pts=[v[1+3*i:4+3*i] for i in range(n)]
    if X<0 or any(sum(x*x for x in p)>(1+1e-9)**2 for p in pts):return 0
    d2=min(sum((pts[i][k]-pts[j][k])**2 for k in range(3)) for i in range(n) for j in range(i))
    D=math.sqrt(d2)
    if not close(X,D,1e-6):return 0
    low=60*X/R
    return low if low<=60 else min(100,60+math.log(X/R))

try:p=score(*sys.argv[1:4])
except RuntimeError as e:
    print('GRADER ERROR:',e,file=sys.stderr);sys.exit(2)
except Exception:p=0
print('POINTS',p)
