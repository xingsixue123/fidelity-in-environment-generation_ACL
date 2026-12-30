import sys,math

def main():
    n=int(open(sys.argv[1]).read())
    data=open(sys.argv[2],'rb').read(1000001)
    if len(data)>1000000: return 0
    a=data.split()
    if len(a)!=1+3*n: return 0
    vals=[float(v) for v in a]
    if not all(math.isfinite(v) for v in vals): return 0
    claimed=vals[0]
    if claimed<0 or claimed>2+1e-6: return 0
    pts=[tuple(vals[1+3*i:4+3*i]) for i in range(n)]
    for x,y,z in pts:
        if math.sqrt(x*x+y*y+z*z)>1+1e-9: return 0
    d2=min((x-X)**2+(y-Y)**2+(z-Z)**2
           for i,(x,y,z) in enumerate(pts) for X,Y,Z in pts[i+1:])
    actual=math.sqrt(d2)
    if abs(claimed-actual)>1e-6*max(1,abs(claimed),actual): return 0
    ref=float(open(sys.argv[3]).read().strip())
    if not math.isfinite(ref) or ref<=0: return 0
    low=60*claimed/ref
    return low if low<=60 else min(100,60+math.log(claimed/ref))

try: print('POINTS',main())
except Exception: print('POINTS 0')
