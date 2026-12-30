#!/usr/bin/env python3
import sys
import math


def main():
    if len(sys.argv) != 4:
        print("POINTS 0")
        return
    try:
        n = int(open(sys.argv[1], "r", errors="replace").read().split()[0])
        toks = open(sys.argv[2], "r", errors="replace").read().split()
        ref_toks = open(sys.argv[3], "r", errors="replace").read().split()
        ref = float(ref_toks[0])
    except Exception:
        print("POINTS 0")
        return
    if len(toks) != 1 + 3 * n:
        print("POINTS 0")
        return
    try:
        claim = float(toks[0])
        vals = list(map(float, toks[1:]))
    except Exception:
        print("POINTS 0")
        return
    if not math.isfinite(claim) or not all(math.isfinite(v) for v in vals):
        print("POINTS 0")
        return
    pts = [(vals[3 * i], vals[3 * i + 1], vals[3 * i + 2]) for i in range(n)]
    for x, y, z in pts:
        if x * x + y * y + z * z > 1.0 + 2e-9:
            print("POINTS 0")
            return
    if n <= 1:
        actual = float("inf")
    else:
        best = float("inf")
        for i in range(n):
            x1, y1, z1 = pts[i]
            for j in range(i):
                x2, y2, z2 = pts[j]
                d2 = (x1 - x2) ** 2 + (y1 - y2) ** 2 + (z1 - z2) ** 2
                if d2 < best:
                    best = d2
        actual = math.sqrt(best)
    if n <= 1:
        print("POINTS 0")
        return
    if abs(claim - actual) > 1e-6 * max(1.0, abs(actual)):
        print("POINTS 0")
        return
    if claim <= 0.0 or ref <= 0.0:
        print("POINTS 0")
        return
    low = 60.0 * claim / ref
    if low <= 60.0:
        score = max(0.0, low)
    else:
        score = min(100.0, 60.0 + math.log(claim / ref))
    print("POINTS %.10f" % score)


if __name__ == "__main__":
    main()
