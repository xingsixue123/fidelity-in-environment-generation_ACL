import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import *


def real(s):
    if len(s) > 80:
        raise Invalid()
    x = float(s)
    if not math.isfinite(x):
        raise Invalid()
    return x


def check(inp, out, ref):
    n = int(tokens(inp)[0])
    a = Reader(tokens(out, 120_000))
    claimed = real(a.next())
    if claimed < 0:
        raise Invalid()
    pts = []
    for _ in range(n):
        p = tuple(real(a.next()) for _ in range(3))
        norm = sum(z*z for z in p)
        if norm > 1 + 2e-9:
            raise Invalid()
        pts.append(p)
    a.end()
    d2 = min(sum((p[k]-q[k])**2 for k in range(3)) for i, p in enumerate(pts) for q in pts[:i])
    actual = math.sqrt(d2)
    if abs(actual - claimed) > 1e-6 * max(1, abs(actual), abs(claimed)):
        raise Invalid()
    r = real(tokens(ref, 1000)[0])
    if r <= 0:
        raise Invalid()
    return max_score(actual, r, 60 * actual/r)


run(check)
