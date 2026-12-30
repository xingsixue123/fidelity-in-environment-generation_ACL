import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import Invalid, tokens, integer, answer


def check(inp, out, ref):
    n, m = map(int, Path(inp).read_text().split())
    t = tokens(out)
    if not t: raise Invalid()
    k = integer(t[0])
    if not 0 <= k <= n*m or len(t) != 1+2*k: raise Invalid()
    # Each column pair may coexist in at most one row.
    # Transpose to minimize the number of pairs per row.
    if n < m:
        small, large = n, m
        transpose = True
    else:
        small, large = m, n
        transpose = False
    rows = [[] for _ in range(large)]
    cells = set()
    for i in range(k):
        r = integer(t[1+2*i]); c = integer(t[2+2*i])
        if not (1 <= r <= n and 1 <= c <= m) or (r,c) in cells: raise Invalid()
        cells.add((r,c))
        if transpose: r,c = c,r
        rows[r-1].append(c-1)
    pair_seen = set()
    for row in rows:
        for i in range(len(row)):
            for j in range(i):
                a,b = sorted((row[i],row[j]))
                code = a*small+b
                if code in pair_seen: raise Invalid()
                pair_seen.add(code)
    U = math.floor(min(n*math.sqrt(m)+m, m*math.sqrt(n)+n, n*m))
    low = 100*min(1,k/(1.5*U))
    return low if low <= 60 else min(100,60+math.log(k/(.9*U)))


if __name__ == '__main__': answer(check)
