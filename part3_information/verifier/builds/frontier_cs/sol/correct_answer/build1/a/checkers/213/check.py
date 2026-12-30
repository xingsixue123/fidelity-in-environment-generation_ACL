import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import *


def check(inp, out, ref):
    a = Reader(tokens(inp))
    n = a.int()
    p = [a.int() for _ in range(n)]
    a.end()
    ans = Reader(tokens(out, 3_000_000))
    length = ans.int(1, n)
    count = ans.int(0, 230*n)
    for _ in range(count):
        l, r, d = ans.int(1, n), ans.int(1, n), ans.int(0, 1)
        if r-l+1 != length:
            raise Invalid()
        l -= 1
        if d == 0:
            first = p[l]
            p[l:r-1] = p[l+1:r]
            p[r-1] = first
        else:
            last = p[r-1]
            p[l+1:r] = p[l:r-1]
            p[l] = last
    ans.end()
    if p != list(range(1, n+1)):
        raise Invalid()
    return min_score(count, 23*n, 60*max(0, (230*n-count)/(207*n)))


run(check)
