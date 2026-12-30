#!/usr/bin/env python3
"""Checker for 6 (World Map).
usage: check.py <input> <contestant output> <reference file (unused)>

Input: T, then T scenarios (N M, M pairs). Output: for each scenario
P, Q[0..P-1], then the P rows (whitespace-separated; the blank line is optional)."""
import sys, os, math, re

INT_RE = re.compile(r'^[+-]?\d{1,18}$')
MAX_BYTES = 2 * 1024 * 1024  # valid output <= ~250 KB
KMAX = 240


def finish(points, msg=""):
    if msg:
        print(msg)
    points = min(100.0, max(0.0, points))
    print("POINTS %.6f" % points)
    sys.exit(0)


class Toks:
    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def int(self, lo, hi, what):
        if self.i >= len(self.t):
            finish(0.0, "unexpected end of output while reading %s" % what)
        s = self.t[self.i]
        self.i += 1
        if not INT_RE.match(s):
            finish(0.0, "%s: not an integer (%r)" % (what, s[:40]))
        v = int(s)
        if v < lo or v > hi:
            finish(0.0, "%s: %d not in [%d, %d]" % (what, v, lo, hi))
        return v


def main():
    if len(sys.argv) < 3:
        finish(0.0, "usage error")
    it = iter(open(sys.argv[1]).read().split())
    T = int(next(it))
    scen = []
    for _ in range(T):
        N = int(next(it)); M = int(next(it))
        edges = set()
        for _ in range(M):
            a = int(next(it)); b = int(next(it))
            edges.add((min(a, b), max(a, b)))
        scen.append((N, edges))

    try:
        if os.path.getsize(sys.argv[2]) > MAX_BYTES:
            finish(0.0, "output too large")
        with open(sys.argv[2], 'rb') as f:
            text = f.read(MAX_BYTES + 1).decode('ascii')
    except Exception:
        finish(0.0, "cannot read output")
    tk = Toks(text.split())
    scores = []
    msgs = []
    for s, (N, edges) in enumerate(scen):
        K = tk.int(1, KMAX, "scenario %d: P" % (s + 1))
        for i in range(K):
            tk.int(K, K, "scenario %d: Q[%d] (must equal P)" % (s + 1, i))
        C = []
        for i in range(K):
            row = []
            for j in range(K):
                row.append(tk.int(1, N, "scenario %d: C[%d][%d]" % (s + 1, i, j)))
            C.append(row)
        seen = set()
        for row in C:
            seen.update(row)
        if len(seen) != N:
            missing = min(set(range(1, N + 1)) - seen)
            finish(0.0, "scenario %d: color %d does not appear" % (s + 1, missing))
        adj = set()
        for i in range(K):
            ri = C[i]
            for j in range(K):
                c = ri[j]
                if j + 1 < K:
                    d = ri[j + 1]
                    if c != d:
                        adj.add((c, d) if c < d else (d, c))
                if i + 1 < K:
                    d = C[i + 1][j]
                    if c != d:
                        adj.add((c, d) if c < d else (d, c))
        bad = adj - edges
        if bad:
            finish(0.0, "scenario %d: colors %d and %d are adjacent on the map but not in the document" % ((s + 1,) + min(bad)))
        miss = edges - adj
        if miss:
            finish(0.0, "scenario %d: countries %d and %d are adjacent but never touch on the map" % ((s + 1,) + min(miss)))
        x = K
        L = 60.0 * max(0.0, (6.0 - x / N) / 4.5)
        P = L if L <= 60.0 else min(100.0, 60.0 + math.log(1.5 * N / x))
        scores.append(P)
        msgs.append("scenario %d: N=%d K=%d points=%.6f" % (s + 1, N, K, P))
    if tk.i != len(tk.t):
        finish(0.0, "extra data after the last map")
    # A file with several scenarios is worth its worst scenario (all tests have T=1).
    finish(min(scores) if scores else 0.0, "ok: " + "; ".join(msgs))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:
        print("checker error: %r" % (e,))
        print("POINTS 0")
