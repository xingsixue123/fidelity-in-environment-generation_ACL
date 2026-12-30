import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import tokens, integer, upper, finish


def check(inp, out, ref):
    z = list(map(int, Path(inp).read_text().split()))
    t = z[0]
    cases = []
    at = 1
    for _ in range(t):
        n, m = z[at:at+2]
        at += 2
        edges = set()
        for _ in range(m):
            a,b = z[at:at+2]
            at += 2
            edges.add((a,b))
        cases.append((n,edges))
    a = tokens(out, 3000000)
    pos = 0
    points = []
    for n, edges in cases:
        if pos >= len(a): return 0
        k = integer(a[pos]); pos += 1
        if not 1 <= k <= 240: return 0
        if pos+k > len(a): return 0
        lens = [integer(x) for x in a[pos:pos+k]]; pos += k
        if any(x != k for x in lens) or pos+k*k > len(a): return 0
        grid = [integer(x) for x in a[pos:pos+k*k]]; pos += k*k
        if any(not 1 <= x <= n for x in grid) or len(set(grid)) != n: return 0
        seen = set()
        for i in range(k):
            for j in range(k):
                u = grid[i*k+j]
                if i+1 < k:
                    v=grid[(i+1)*k+j]
                    if u != v: seen.add((min(u,v),max(u,v)))
                if j+1 < k:
                    v=grid[i*k+j+1]
                    if u != v: seen.add((min(u,v),max(u,v)))
        if seen != edges: return 0
        x = k/n
        lower = 60*max(0,(6-x)/4.5)
        points.append(upper(k,1.5*n,lower))
    if pos != len(a): return 0
    return sum(points)/len(points)


if __name__ == '__main__': finish(check)
