import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import Reader, finish, lower_min


def check(inp, out, ref):
    a = Reader(inp)
    if a.int() != 1:
        raise ValueError('one scenario expected')
    n, m = a.int(), a.int()
    edges = {tuple(sorted((a.int(), a.int()))) for _ in range(m)}
    o = Reader(out)
    k = o.int()
    if not 1 <= k <= 240:
        return 0
    if any(o.int() != k for _ in range(k)):
        return 0
    grid = [[o.int() for _ in range(k)] for _ in range(k)]
    o.end()
    seen = set()
    actual = set()
    for i in range(k):
        for j in range(k):
            x = grid[i][j]
            if not 1 <= x <= n:
                return 0
            seen.add(x)
            if i and x != grid[i-1][j]:
                actual.add(tuple(sorted((x, grid[i-1][j]))))
            if j and x != grid[i][j-1]:
                actual.add(tuple(sorted((x, grid[i][j-1]))))
    if len(seen) != n or actual != edges:
        return 0
    return lower_min(k, 1.5*n, lambda x: 60*max(0, (6-x/n)/4.5))


finish(check)
