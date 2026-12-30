#!/usr/bin/env python3
"""Checker for 15 (prefix/suffix swap permutation).
usage: check.py <input> <contestant output> <reference file (unused)>

Target permutation: for n >= 4 the operations generate the full symmetric group
(verified by BFS for n = 4..8, diameter <= 6 << 4n), so the lexicographically
smallest permutation reachable within 4n operations is the identity.
For n = 3 the only operation is (1,1) (reverse), so the target is min(p, reversed p)."""
import sys, os, math, re

INT_RE = re.compile(r'^[+-]?\d{1,18}$')
MAX_BYTES = 1024 * 1024  # valid output <= ~160 KB


def finish(points, msg=""):
    if msg:
        print(msg)
    points = min(100.0, max(0.0, points))
    print("POINTS %.6f" % points)
    sys.exit(0)


def main():
    if len(sys.argv) < 3:
        finish(0.0, "usage error")
    it = open(sys.argv[1]).read().split()
    n = int(it[0])
    p = [int(v) for v in it[1:1 + n]]
    if n == 3:
        target = min(p, p[::-1])
    else:
        target = list(range(1, n + 1))
    limit = 4 * n

    try:
        if os.path.getsize(sys.argv[2]) > MAX_BYTES:
            finish(0.0, "output too large")
        with open(sys.argv[2], 'rb') as f:
            text = f.read(MAX_BYTES + 1).decode('ascii')
    except Exception:
        finish(0.0, "cannot read output")
    toks = text.split()
    if not toks:
        finish(0.0, "empty output")

    def geti(k):
        t = toks[k]
        if not INT_RE.match(t):
            finish(0.0, "not an integer: %r" % t[:40])
        return int(t)

    m = geti(0)
    if m < 0 or m > limit:
        finish(0.0, "m=%d outside [0, 4n=%d]" % (m, limit))
    if len(toks) != 1 + 2 * m:
        finish(0.0, "expected exactly %d integers after m, got %d" % (2 * m, len(toks) - 1))
    cur = p[:]
    for k in range(m):
        x = geti(1 + 2 * k)
        y = geti(2 + 2 * k)
        if not (x > 0 and y > 0 and x + y < n):
            finish(0.0, "operation %d: invalid x=%d y=%d" % (k + 1, x, y))
        cur = cur[n - y:] + cur[x:n - y] + cur[:x]
    if cur != target:
        finish(0.0, "final permutation is not the lexicographically smallest reachable one")
    x = m
    if x == 0:
        finish(100.0, "ok: already optimal with 0 operations")
    a = 2 * n + 1
    L = 60.0 * max(0.0, (4 * n - x) / (2 * n - 1))
    if L <= 60.0:
        P = L
    else:
        P = min(100.0, 60.0 + math.log(a / x))
    finish(P, "ok: n=%d m=%d" % (n, m))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:
        print("checker error: %r" % (e,))
        print("POINTS 0")
