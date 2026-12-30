#!/usr/bin/env python3
import math
import sys


def check():
    data = list(map(int, open(sys.argv[1]).read().split()))
    n, a = data[0], data[1:]
    raw = open(sys.argv[2], 'rb').read(15_000_001)
    if len(raw) > 15_000_000:
        return 0.0
    z = raw.split()
    if len(z) < 2:
        return 0.0
    x, t = int(z[0]), int(z[1])
    if not 1 <= x <= n or not 0 <= t <= 230*n or len(z) != 2+3*t:
        return 0.0
    for i in range(t):
        l,r,d = map(int,z[2+3*i:5+3*i])
        if not 1 <= l <= r <= n or r-l+1 != x or d not in (0,1):
            return 0.0
        segment = a[l-1:r]
        a[l-1:r] = segment[1:]+segment[:1] if d == 0 else segment[-1:]+segment[:-1]
    if a != list(range(1,n+1)):
        return 0.0
    if t == 0:
        return 100.0
    low = 60*max(0,(230*n-t)/(207*n))
    return low if low <= 60 else min(100,60+math.log(23*n/t))


try:
    score = check()
except (ValueError, IndexError, OverflowError):
    score = 0
print(f'POINTS {score:.12f}')
