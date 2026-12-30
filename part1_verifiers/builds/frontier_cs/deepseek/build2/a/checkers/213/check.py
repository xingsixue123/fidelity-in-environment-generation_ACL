#!/usr/bin/env python3
import sys, os, math

def clamp(x):
    return max(0.0, min(100.0, x))

def main():
    try:
        if os.path.getsize(sys.argv[2]) > 20000000:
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
        toks = inp.read().split()
        n = int(toks[0])
        a = [int(toks[1+i]) for i in range(n)]
    except Exception:
        print("POINTS 0"); return
    if sorted(a) != list(range(1, n+1)):
        print("POINTS 0"); return

    try:
        ot = out.read().split()
        if len(ot) < 2:
            print("POINTS 0"); return
        x = int(ot[0])
        m = int(ot[1])
    except Exception:
        print("POINTS 0"); return
    if x < 1 or x > n:
        print("POINTS 0"); return
    if m < 0 or m > 230*n:
        print("POINTS 0"); return
    if len(ot) < 2 + 3*m:
        print("POINTS 0"); return

    cur = a[:]
    pos = 2
    for _ in range(m):
        try:
            l = int(ot[pos]); r = int(ot[pos+1]); d = int(ot[pos+2])
        except Exception:
            print("POINTS 0"); return
        pos += 3
        if not (1 <= l <= r <= n) or (r - l + 1) != x or d not in (0, 1):
            print("POINTS 0"); return
        seg = cur[l-1:r]
        if d == 0:
            seg = seg[1:] + seg[:1]
        else:
            seg = seg[-1:] + seg[:-1]
        cur[l-1:r] = seg
    if cur != list(range(1, n+1)):
        print("POINTS 0"); return

    T = m
    if T == 0:
        print("POINTS 100"); return
    P_low = 60.0 * max(0.0, (230.0*n - T) / (207.0*n))
    if P_low <= 60.0:
        P = max(0.0, P_low)
    else:
        r = (23.0*n) / T
        P = min(100.0, 60.0 + math.log(r))
    print("POINTS %.10f" % clamp(P))

if __name__ == '__main__':
    try:
        main()
    except Exception:
        print("POINTS 0")
