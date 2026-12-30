#!/usr/bin/env python3
import sys, os, math

def clamp(x):
    return max(0.0, min(100.0, x))

def apply_op(seq, x, y):
    # [prefix len x | middle | suffix len y] -> [suffix | middle | prefix]
    n = len(seq)
    return seq[n-y:] + seq[x:n-y] + seq[:x]

def main():
    try:
        if os.path.getsize(sys.argv[2]) > 1000000:
            print("POINTS 0"); return
    except Exception:
        pass
    if len(sys.argv) < 3:
        print("POINTS 0"); return
    try:
        inp = open(sys.argv[1], errors='replace'); out = open(sys.argv[2], errors='replace')
    except Exception:
        print("POINTS 0"); return
    try:
        it = iter(inp.read().split())
        n = int(next(it))
        p = [int(next(it)) for _ in range(n)]
    except Exception:
        print("POINTS 0"); return
    if sorted(p) != list(range(1, n+1)):
        print("POINTS 0"); return

    # Lexicographically smallest reachable permutation within 4n operations.
    if n == 3:
        rev = p[::-1]
        target = p if p <= rev else rev
    else:
        # For n >= 4 the operations generate the full symmetric group and the
        # sorted permutation is reachable well within 4n operations.
        target = list(range(1, n+1))

    try:
        toks = out.read().split()
        if not toks:
            print("POINTS 0"); return
        m = int(toks[0])
        if m < 0 or m > 4*n:
            print("POINTS 0"); return
        if len(toks) < 1 + 2*m:
            print("POINTS 0"); return
        ops = []
        pos = 1
        for _ in range(m):
            x = int(toks[pos]); y = int(toks[pos+1]); pos += 2
            ops.append((x, y))
        # ignore extra tokens (trailing), but they should not be there
    except Exception:
        print("POINTS 0"); return

    seq = p[:]
    for (x, y) in ops:
        if not (x > 0 and y > 0 and x + y < n):
            print("POINTS 0"); return
        seq = apply_op(seq, x, y)
    if seq != target:
        print("POINTS 0"); return

    T = m
    if T == 0:
        print("POINTS 100"); return
    a = 2.0*n + 1.0
    L = 60.0 * max(0.0, (4.0*n - T) / (2.0*n - 1.0))
    if L <= 60.0:
        P = L
    else:
        P = min(100.0, 60.0 + math.log(a / T))
    print("POINTS %.10f" % clamp(P))

if __name__ == '__main__':
    try:
        main()
    except Exception:
        print("POINTS 0")
