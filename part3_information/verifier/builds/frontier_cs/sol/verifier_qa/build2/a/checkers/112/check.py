#!/usr/bin/env python3
import math
import sys


def close(a, b, tol):
    return abs(a-b) <= tol*max(1, abs(a), abs(b))


def check():
    n = int(open(sys.argv[1]).read().strip())
    with open(sys.argv[3]) as f:
        ref = f.read().split()
    try:
        R = float(ref[0])
    except (ValueError, IndexError):
        raise RuntimeError('missing or invalid reference distance')
    if not math.isfinite(R) or R <= 0:
        raise RuntimeError('missing or invalid reference distance')
    raw = open(sys.argv[2], 'rb').read(100_001)
    if len(raw) > 100_000:
        return 0.0
    z = raw.split()
    if len(z) != 1+3*n:
        return 0.0
    a = [float(v) for v in z]
    if not all(math.isfinite(v) for v in a):
        return 0.0
    X = a[0]
    pts = [a[i:i+3] for i in range(1,len(a),3)]
    for x,y,z in pts:
        norm2 = x*x+y*y+z*z
        if norm2 > (1+1e-9)**2:
            return 0.0
    actual2 = min((pts[i][0]-pts[j][0])**2 + (pts[i][1]-pts[j][1])**2 + (pts[i][2]-pts[j][2])**2
                  for i in range(n) for j in range(i))
    actual = math.sqrt(actual2)
    if X < 0 or not close(X, actual, 1e-6):
        return 0.0
    low = 60*X/R
    return low if low <= 60 else min(100,60+math.log(X/R))


try:
    score = check()
except (ValueError, IndexError, OverflowError):
    score = 0
print(f'POINTS {score:.12f}')
