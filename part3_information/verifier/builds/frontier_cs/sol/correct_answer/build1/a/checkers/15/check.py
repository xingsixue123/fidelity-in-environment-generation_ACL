import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import *


def check(inp, out, ref):
    a = Reader(tokens(inp))
    n = a.int()
    p = [a.int() for _ in range(n)]
    a.end()
    ans = Reader(tokens(out, 100_000))
    count = ans.int(0, 4*n)
    original = p[:]
    for _ in range(count):
        x, y = ans.int(1, n-2), ans.int(1, n-2)
        if x+y >= n:
            raise Invalid()
        p = p[n-y:] + p[x:n-y] + p[:x]
    ans.end()
    target = sorted(p)
    if n == 3:
        other = original[2:] + original[1:2] + original[:1]
        target = min(original, other)
    if p != target:
        raise Invalid()
    return min_score(count, 2*n+1, 60*max(0, (4*n-count)/(2*n-1)))


run(check)
