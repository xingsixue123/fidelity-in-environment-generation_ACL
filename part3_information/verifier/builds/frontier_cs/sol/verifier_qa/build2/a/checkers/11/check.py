#!/usr/bin/env python3
import math
import sys
from collections import deque


def check():
    with open(sys.argv[1]) as f:
        n, m = map(int, f.readline().split())
        grid = [f.readline().strip() for _ in range(n)]
        sr, sc, er, ec = map(int, f.readline().split())
    sr -= 1; sc -= 1; er -= 1; ec -= 1
    raw = open(sys.argv[2], 'rb').read(2_000_001)
    if len(raw) > 2_000_000:
        return 0.0
    if not raw:
        return 0.0
    first, _, rest = raw.partition(b'\n')
    if first.endswith(b'\r'):
        first = first[:-1]
    if any(c not in (10,13) for c in rest):
        return 0.0
    seq = first.decode('latin1')
    b = sum(row.count('1') for row in grid)
    if seq == '-1':
        seen = {(sr, sc)}
        q = deque(seen)
        while q:
            r, c = q.popleft()
            for dr, dc in ((1,0),(-1,0),(0,1),(0,-1)):
                rr, cc = r+dr, c+dc
                if 0 <= rr < n and 0 <= cc < m and grid[rr][cc] == '1' and (rr,cc) not in seen:
                    seen.add((rr,cc)); q.append((rr,cc))
        return 100.0 if len(seen) != b or (er,ec) not in seen else 0.0
    if len(seq) > 1_000_000 or seq != seq[::-1]:
        return 0.0
    r, c = sr, sc
    seen = {(r,c)}
    moves = {'L':(0,-1), 'R':(0,1), 'U':(-1,0), 'D':(1,0)}
    for ch in seq:
        dr, dc = moves.get(ch, (0,0))
        rr, cc = r+dr, c+dc
        if 0 <= rr < n and 0 <= cc < m and grid[rr][cc] == '1':
            r,c = rr,cc
        seen.add((r,c))
    if (r,c) != (er,ec) or len(seen) != b:
        return 0.0
    x = len(seq)
    if x == 0:
        return 100.0
    a = 12*b*max(n,m)
    low = 60*max(0, 2-x/a)
    return low if low <= 60 else min(100, 60+math.log(a/x))


try:
    score = check()
except (ValueError, IndexError, OverflowError):
    score = 0
print(f'POINTS {score:.12f}')
