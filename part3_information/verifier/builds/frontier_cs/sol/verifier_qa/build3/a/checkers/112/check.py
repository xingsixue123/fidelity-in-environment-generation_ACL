import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import Reader


def real(t):
    x = float(t)
    if not math.isfinite(x):
        raise ValueError('nonfinite')
    return x


def check(inp,out,ref):
    a = Reader(inp)
    n = a.int()
    try:
        with open(ref,'rb') as f:
            rr = f.read().split()
        R = real(rr[0])
        if R <= 0:
            raise ValueError('nonpositive reference')
    except Exception as e:
        raise RuntimeError('missing or invalid reference') from e
    o = Reader(out)
    X = real(o.get())
    pts = []
    for _ in range(n):
        x,y,z = real(o.get()),real(o.get()),real(o.get())
        if x*x+y*y+z*z > (1+1e-9)**2:
            return 0
        pts.append((x,y,z))
    o.end()
    actual = min(math.dist(pts[i],pts[j]) for i in range(n) for j in range(i))
    if abs(X-actual)>1e-6*max(1,abs(actual),abs(X)):
        return 0
    if X<=0:
        return 0
    L=60*X/R
    return L if L<=60 else min(100,60+math.log(X/R))


try:
    result = check(sys.argv[1],sys.argv[2],sys.argv[3])
except (RuntimeError, FileNotFoundError) as e:
    print(f'grader failure: {e}', file=sys.stderr)
    sys.exit(2)
except Exception:
    result = 0
print('POINTS', max(0.0,min(100.0,result)))
