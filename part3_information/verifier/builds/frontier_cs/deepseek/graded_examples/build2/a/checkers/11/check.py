#!/usr/bin/env python3
import sys, math

DIRS = {'L': (0, -1), 'R': (0, 1), 'U': (-1, 0), 'D': (1, 0)}

def fail():
    print("POINTS 0")
    sys.exit(0)

def main():
    if len(sys.argv) < 4:
        fail()
    inp, outp, refp = sys.argv[1], sys.argv[2], sys.argv[3]

    impossible = False
    try:
        with open(refp, 'r', errors='replace') as f:
            s = f.read().strip()
        if s:
            impossible = (s[0] == '1')
    except Exception:
        impossible = False

    try:
        with open(inp, 'r', errors='replace') as f:
            toks = f.read().split()
        n = int(toks[0]); m = int(toks[1])
        grid = toks[2:2 + n]
        sr = int(toks[2 + n]) - 1
        sc = int(toks[3 + n]) - 1
        er = int(toks[4 + n]) - 1
        ec = int(toks[5 + n]) - 1
    except Exception:
        fail()
    if n < 1 or m < 1 or len(grid) != n:
        fail()
    for row in grid:
        if len(row) != m:
            fail()
    B = 12 * sum(row.count('1') for row in grid) * max(n, m)

    try:
        with open(outp, 'rb') as f:
            data = f.read(3_000_001)
        if len(data) > 3_000_000:
            fail()
    except Exception:
        fail()
    try:
        text = data.decode('latin-1')
    except Exception:
        fail()
    lines = text.splitlines()
    if not lines:
        walk = ''
    else:
        walk = lines[0]
        for extra in lines[1:]:
            if extra.strip() != '':
                fail()

    if walk == '-1':
        if impossible:
            print("POINTS 100")
        else:
            print("POINTS 0")
        return

    if walk != walk.strip():
        fail()
    if len(walk) > 1_000_000:
        fail()
    for ch in walk:
        if ch not in DIRS:
            fail()

    if walk != walk[::-1]:
        fail()

    r, c = sr, sc
    if not (0 <= r < n and 0 <= c < m and grid[r][c] == '1'):
        fail()
    visited = [[False] * m for _ in range(n)]
    visited[r][c] = True
    for ch in walk:
        dr, dc = DIRS[ch]
        nr, nc = r + dr, c + dc
        if 0 <= nr < n and 0 <= nc < m and grid[nr][nc] == '1':
            r, c = nr, nc
        visited[r][c] = True
    if (r, c) != (er, ec):
        fail()
    for i in range(n):
        row = grid[i]
        for j in range(m):
            if row[j] == '1' and not visited[i][j]:
                fail()

    x = len(walk)
    if x == 0:
        P = 100.0
    else:
        L = 60.0 * max(0.0, 2.0 - x / B)
        if L <= 60.0:
            P = L
        else:
            P = min(100.0, 60.0 + math.log(B / x))
    P = max(0.0, min(100.0, P))
    print("POINTS %.10f" % P)

if __name__ == '__main__':
    main()
