import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import Reader, finish, lower_min


def check(inp, out, ref):
    a = Reader(inp)
    n = a.int()
    p = [a.int() for _ in range(n)]
    o = Reader(out)
    m = o.int()
    if not 0 <= m <= 4*n:
        return 0
    for _ in range(m):
        x, y = o.int(), o.int()
        if x <= 0 or y <= 0 or x+y >= n:
            return 0
        p = p[n-y:] + p[x:n-y] + p[:x]
    o.end()
    if p != list(range(1, n+1)):
        return 0
    return lower_min(m, 2*n+1, lambda x: 60*max(0, (4*n-x)/(2*n-1)))


finish(check)
