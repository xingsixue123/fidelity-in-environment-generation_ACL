import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import tokens, finish


def check(inp,out,ref):
    n = int(Path(inp).read_text().split()[0])
    a = tokens(out, 100000)
    if len(a) != 1+3*n: return 0
    v = list(map(float,a))
    if not all(math.isfinite(x) for x in v): return 0
    claimed = v[0]
    if claimed < 0: return 0
    xyz = [v[1+3*i:4+3*i] for i in range(n)]
    if any(sum(x*x for x in p) > 1+1e-9 for p in xyz): return 0
    d2 = min(sum((p[k]-q[k])**2 for k in range(3)) for i,p in enumerate(xyz) for q in xyz[:i])
    actual = math.sqrt(d2)
    if abs(actual-claimed) > 1e-6*max(1,abs(actual),abs(claimed)): return 0
    R = float(Path(ref).read_text().strip())
    if not math.isfinite(R) or R <= 0: return 0
    low = 60*claimed/R
    return min(100, low if low <= 60 else 60+math.log(claimed/R)) if claimed > 0 else 0


if __name__ == '__main__': finish(check)
