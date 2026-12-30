import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import *


def check(inp, out, ref):
    a = Reader(tokens(inp))
    t = a.int()
    cases = []
    for _ in range(t):
        n, m = a.int(), a.int()
        edges = set()
        for _ in range(m):
            u, v = a.int(1, n), a.int(1, n)
            edges.add((min(u, v), max(u, v)))
        cases.append((n, edges))
    a.end()
    ans = Reader(tokens(out, 3_000_000))
    scores = []
    for n, edges in cases:
        k = ans.int(1, 240)
        sizes = [ans.int(1, 240) for _ in range(k)]
        if any(size != k for size in sizes):
            raise Invalid()
        grid = [[ans.int(1, n) for _ in range(k)] for _ in range(k)]
        present = set()
        found = set()
        for r in range(k):
            for c in range(k):
                v = grid[r][c]
                present.add(v)
                for nr, nc in ((r+1, c), (r, c+1)):
                    if nr < k and nc < k:
                        w = grid[nr][nc]
                        if v != w:
                            pair = (min(v, w), max(v, w))
                            if pair not in edges:
                                raise Invalid()
                            found.add(pair)
        if len(present) != n or found != edges:
            raise Invalid()
        scores.append(min_score(k, 1.5*n, 60*max(0, (6-k/n)/4.5)))
    ans.end()
    return sum(scores)/t


run(check)
