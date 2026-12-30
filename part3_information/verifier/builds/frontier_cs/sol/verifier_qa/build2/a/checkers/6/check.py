#!/usr/bin/env python3
import math
import sys


def check():
    data = list(map(int, open(sys.argv[1]).read().split()))
    t = data[0]
    if t != 1:
        return 0.0
    n, m = data[1:3]
    edges = {tuple(sorted(data[i:i+2])) for i in range(3, 3 + 2*m, 2)}
    raw = open(sys.argv[2], 'rb').read(1_000_001)
    if len(raw) > 1_000_000:
        return 0.0
    z = raw.split()
    if not z:
        return 0.0
    k = int(z[0])
    if not 1 <= k <= 240 or len(z) != 1 + k + k*k:
        return 0.0
    a = list(map(int, z[1:]))
    if any(q != k for q in a[:k]):
        return 0.0
    grid = a[k:]
    if any(not 1 <= v <= n for v in grid) or len(set(grid)) != n:
        return 0.0
    observed = set()
    for i in range(k):
        for j in range(k):
            v = grid[i*k+j]
            for w in (grid[i*k+j+1] if j+1 < k else v,
                      grid[(i+1)*k+j] if i+1 < k else v):
                if v != w:
                    e = (min(v, w), max(v, w))
                    if e not in edges:
                        return 0.0
                    observed.add(e)
    if observed != edges:
        return 0.0
    low = 60*max(0, (6-k/n)/4.5)
    return low if low <= 60 else min(100, 60+math.log(1.5*n/k))


try:
    score = check()
except (ValueError, IndexError, OverflowError):
    score = 0
print(f'POINTS {score:.12f}')
