#!/usr/bin/env python3
# Checker for problem 15 (prefix/suffix swap to the lexicographically smallest permutation).
import sys, math


def points(x):
    print("POINTS %.6f" % x)
    sys.exit(0)


def target_of(p):
    n = len(p)
    if n == 3:
        # only operation is (1,1): reachable set is {p, reversed p}
        q = [p[2], p[1], p[0]]
        return min(list(p), q)
    # for n >= 4 the operations generate the full symmetric group with tiny
    # diameter (verified by BFS for n <= 8), so the identity is reachable
    return list(range(1, n + 1))


def main():
    inp = open(sys.argv[1]).read().split()
    n = int(inp[0])
    p = [int(v) for v in inp[1:1 + n]]
    with open(sys.argv[2], 'rb') as f:
        raw = f.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        points(0)  # far larger than any valid output
    toks = raw.split()
    if not toks:
        points(0)
    try:
        vals = [int(t) for t in toks]
    except Exception:
        points(0)
    m = vals[0]
    if m < 0 or m > 4 * n or len(vals) != 1 + 2 * m:
        points(0)
    cur = list(p)
    for i in range(m):
        x, y = vals[1 + 2 * i], vals[2 + 2 * i]
        if x <= 0 or y <= 0 or x + y >= n:
            points(0)
        cur = cur[n - y:] + cur[x:n - y] + cur[:x]
    if cur != target_of(p):
        points(0)
    if m == 0:
        points(100)
    L = 60.0 * max(0.0, (4 * n - m) / (2 * n - 1))
    if L <= 60:
        points(L)
    points(min(100.0, 60 + math.log((2 * n + 1) / m)))


if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        print("POINTS 0")
