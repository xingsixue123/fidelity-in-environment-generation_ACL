import sys,os,math
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from common import *
def check(inp,out,ref):
    n=int(open(inp).read().strip());z=tokens(out,1000000)
    if len(z)!=1+3*n:return 0
    v=list(map(float,z))
    if not all(math.isfinite(x) for x in v):return 0
    claimed=v[0]
    if claimed<0:return 0
    pts=[v[1+3*i:4+3*i] for i in range(n)]
    for x,y,z in pts:
        norm=x*x+y*y+z*z
        if norm>(1+1e-9)**2:return 0
    best=4.0
    for i in range(n):
        x,y,z=pts[i]
        for a,b,c in pts[:i]:
            dist=(x-a)**2+(y-b)**2+(z-c)**2
            if dist<best:best=dist
    actual=math.sqrt(best)
    if abs(actual-claimed)>1e-6*max(1,abs(actual),abs(claimed)):return 0
    R=float(open(ref).read().strip())
    if R<=0:return 0
    L=60*claimed/R
    return min(100,60+math.log(claimed/R)) if L>60 and claimed>0 else L
main(check)
