#!/usr/bin/env python3
import sys, os, math
from collections import deque

def main():
    try:
        if os.path.getsize(sys.argv[2]) > 5000000:
            print("POINTS 0"); return
    except Exception:
        pass
    data = sys.stdin.buffer.read() if False else None
    # argv: checker input out ref
    if len(sys.argv) < 3:
        print("POINTS 0"); return
    try:
        inp = open(sys.argv[1], 'rb').read().decode('latin1')
    except Exception:
        print("POINTS 0"); return
    try:
        out = open(sys.argv[2], 'rb').read().decode('latin1')
    except Exception:
        out = ''

    # parse input
    lines = inp.splitlines()
    it = 0
    try:
        n, m = map(int, lines[0].split()); it = 1
        grid = [lines[it+i].strip() for i in range(n)]; it += n
        sr, sc, er, ec = map(int, lines[it].split())
    except Exception:
        print("POINTS 0"); return

    def blank(r, c):
        return 0 <= r < n and 0 <= c < m and grid[r][c] == '1'

    b = sum(row.count('1') for row in grid)
    B = 12.0 * b * max(n, m) if b > 0 else 1.0

    # get answer line (first non-empty-after-strip trailing blanks)
    # output: single line, possibly empty
    raw = out
    # take first line
    first = raw.split('\n', 1)[0].rstrip('\r')
    # If the first line is empty but there are later non-empty lines -> malformed
    rest = raw.split('\n', 1)[1] if '\n' in raw else ''
    # allow trailing whitespace-only lines
    stripped_all = raw.strip()
    if stripped_all == '-1':
        ans = '-1'
    elif stripped_all == '':
        ans = ''
    else:
        # must be single non-empty line without whitespace
        if '\n' in stripped_all or '\r' in stripped_all:
            print("POINTS 0"); return
        ans = stripped_all
        if any(ch not in 'LRUD' for ch in ans):
            print("POINTS 0"); return

    def clamp(x):
        return max(0.0, min(100.0, x))

    if ans == '-1':
        # valid certificate iff some blank cell unreachable from start (walk can only stay in component)
        if not blank(sr-1, sc-1):
            print("POINTS 0"); return
        seen = [[False]*m for _ in range(n)]
        q = deque([(sr-1, sc-1)]); seen[sr-1][sc-1] = True
        cnt = 0
        while q:
            r, c = q.popleft(); cnt += 1
            for dr, dc in ((1,0),(-1,0),(0,1),(0,-1)):
                nr, nc = r+dr, c+dc
                if blank(nr, nc) and not seen[nr][nc]:
                    seen[nr][nc] = True; q.append((nr, nc))
        impossible = (cnt < b)
        print("POINTS 100" if impossible else "POINTS 0")
        return

    S = ans
    if len(S) > 1000000:
        print("POINTS 0"); return
    x = len(S)
    # palindrome check
    if S != S[::-1]:
        print("POINTS 0"); return
    # simulate
    r, c = sr-1, sc-1
    visited = set([(r, c)])
    for ch in S:
        nr, nc = r, c
        if ch == 'L': nr, nc = r, c-1
        elif ch == 'R': nr, nc = r, c+1
        elif ch == 'U': nr, nc = r-1, c
        elif ch == 'D': nr, nc = r+1, c
        if blank(nr, nc):
            r, c = nr, nc
        visited.add((r, c))
    if (r, c) != (er-1, ec-1) or len(visited) != b:
        print("POINTS 0"); return
    if x == 0:
        print("POINTS 100"); return
    L = 60.0 * max(0.0, 2.0 - x / B)
    if L <= 60.0:
        P = L
    else:
        P = min(100.0, 60.0 + math.log(B / x))
    print("POINTS %.10f" % clamp(P))

if __name__ == '__main__':
    try:
        main()
    except Exception:
        print("POINTS 0")
