#!/usr/bin/env python3
import math
import sys


def check():
    inp = list(map(int, open(sys.argv[1]).read().split()))
    n, p = inp[0], inp[1:]
    raw = open(sys.argv[2], 'rb').read(100_001)
    if len(raw) > 100_000:
        return 0.0
    z = raw.split()
    if not z:
        return 0.0
    m = int(z[0])
    if not 0 <= m <= 4*n or len(z) != 1+2*m:
        return 0.0
    for i in range(m):
        x, y = int(z[1+2*i]), int(z[2+2*i])
        if x <= 0 or y <= 0 or x+y >= n:
            return 0.0
        p = p[n-y:] + p[x:n-y] + p[:x]
    if n == 3:
        original = inp[1:]
        goal = min(original, [original[2], original[1], original[0]])
    else:
        goal = list(range(1,n+1))
    if p != goal:
        return 0.0
    if m == 0:
        return 100.0
    low = 60*max(0, (4*n-m)/(2*n-1))
    return low if low <= 60 else min(100, 60+math.log((2*n+1)/m))


try:
    score = check()
except (ValueError, IndexError, OverflowError):
    score = 0
print(f'POINTS {score:.12f}')
