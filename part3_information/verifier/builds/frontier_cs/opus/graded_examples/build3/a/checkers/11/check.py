#!/usr/bin/env python3
# Checker for problem 11 (Palindrome Path).
import sys, math

MAXLEN = 10**6


def points(x):
    print("POINTS %.6f" % x)
    sys.exit(0)


def main():
    try:
        inp = open(sys.argv[1], 'rb').read().decode('ascii', 'replace').split()
        n, m = int(inp[0]), int(inp[1])
        g = inp[2:2 + n]
        sr, sc, er, ec = map(int, inp[2 + n:6 + n])
    except Exception:
        points(0)
    s = (sr - 1, sc - 1)
    e = (er - 1, ec - 1)
    blanks = sum(row.count('1') for row in g)

    # reachability from s (a palindrome walk exists iff all blanks are reachable;
    # verified by exhaustive search on small grids)
    seen = {s}
    st = [s]
    while st:
        x, y = st.pop()
        for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            a, b = x + dx, y + dy
            if 0 <= a < n and 0 <= b < m and g[a][b] == '1' and (a, b) not in seen:
                seen.add((a, b))
                st.append((a, b))
    solvable = (len(seen) == blanks)

    try:
        with open(sys.argv[2], 'rb') as f:
            raw = f.read(3 * MAXLEN + 1000)
            extra = f.read(1)
    except Exception:
        points(0)
    if extra:
        points(0)  # absurdly large output
    toks = raw.split()
    if len(toks) == 0:
        S = b''
    elif len(toks) == 1:
        S = toks[0]
    else:
        points(0)

    if S == b'-1':
        points(100 if not solvable else 0)
    if not solvable:
        points(0)
    if len(S) > MAXLEN:
        points(0)
    if S.strip(b'LRUD'):
        points(0)
    if S != S[::-1]:
        points(0)

    # simulate
    grid = [[c == '1' for c in row] for row in g]
    vis = [[False] * m for _ in range(n)]
    x, y = s
    vis[x][y] = True
    cnt = 1
    D = {76: (0, -1), 82: (0, 1), 85: (-1, 0), 68: (1, 0)}  # L R U D
    for ch in S:
        dx, dy = D[ch]
        a, b = x + dx, y + dy
        if 0 <= a < n and 0 <= b < m and grid[a][b]:
            x, y = a, b
            if not vis[x][y]:
                vis[x][y] = True
                cnt += 1
    if cnt != blanks or (x, y) != e:
        points(0)

    xlen = len(S)
    if xlen == 0:
        points(100)
    B = 12 * blanks * max(n, m)
    L = 60 * max(0.0, 2 - xlen / B)
    if L <= 60:
        points(L)
    points(min(100.0, 60 + math.log(B / xlen)))


if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        print("POINTS 0")
