#!/usr/bin/env python3
import sys
import math
from collections import deque


def formula(length, b, nmax):
    if length == 0:
        return 100.0
    ref = 12.0 * b * nmax
    if ref <= 0:
        return 0.0
    low = 60.0 * max(0.0, 2.0 - length / ref)
    if low <= 60.0:
        return max(0.0, low)
    return min(100.0, 60.0 + math.log(ref / length))


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        toks = open(sys.argv[1], "r", errors="replace").read().split()
        n = int(toks[0]); m = int(toks[1])
        grid = toks[2:2 + n]
        sr = int(toks[2 + n]) - 1; sc = int(toks[3 + n]) - 1
        er = int(toks[4 + n]) - 1; ec = int(toks[5 + n]) - 1
        raw = open(sys.argv[2], "rb").read().decode("utf-8", "replace")
    except Exception:
        print("POINTS 0")
        return
    if len(grid) != n or any(len(row) != m for row in grid):
        print("POINTS 0")
        return
    blanks = {(r, c) for r in range(n) for c in range(m) if grid[r][c] == "1"}
    if (sr, sc) not in blanks or (er, ec) not in blanks:
        print("POINTS 0")
        return

    reachable = {(sr, sc)}
    q = deque([(sr, sc)])
    while q:
        r, c = q.popleft()
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            z = (r + dr, c + dc)
            if z in blanks and z not in reachable:
                reachable.add(z)
                q.append(z)
    possible = len(reachable) == len(blanks)

    lines = raw.splitlines()
    if len(lines) > 1:
        print("POINTS 0")
        return
    s = lines[0] if lines else ""
    if s.strip() == "-1":
        print("POINTS 100" if not possible else "POINTS 0")
        return
    if len(s) > 1000000 or any(ch not in "LRUD" for ch in s):
        print("POINTS 0")
        return
    if s != s[::-1]:
        print("POINTS 0")
        return
    r, c = sr, sc
    visited = {(r, c)}
    steps = {"L": (0, -1), "R": (0, 1), "U": (-1, 0), "D": (1, 0)}
    for ch in s:
        dr, dc = steps[ch]
        nr, nc = r + dr, c + dc
        if 0 <= nr < n and 0 <= nc < m and grid[nr][nc] == "1":
            r, c = nr, nc
        visited.add((r, c))
    if (r, c) != (er, ec) or not blanks.issubset(visited):
        print("POINTS 0")
        return
    print("POINTS %.10f" % formula(len(s), len(blanks), max(n, m)))


if __name__ == "__main__":
    main()
