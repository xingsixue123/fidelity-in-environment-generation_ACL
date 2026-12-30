#!/usr/bin/env python3
# Checker for problem 112 (SphereSpread).
import sys, math

# Reference distances (stored reference solution's min distance), keyed by n.
# Used only when the reference file is missing/empty.
REF_BY_N = {
    1000: 0.105173629327094, 999: 0.106079338378147, 998: 0.105390442144341,
    997: 0.105709182611828, 996: 0.105833563933514, 995: 0.105842245854340,
    994: 0.105696276475355, 993: 0.106403442484219, 992: 0.106341402758201,
    991: 0.106222361759446, 990: 0.106563869731213, 123: 0.310910750922602,
    234: 0.227764848449158, 345: 0.181589030877047, 456: 0.158766255564486,
    567: 0.143062578122276, 678: 0.130011073386804, 789: 0.118533858296704,
    890: 0.112044825817843, 527: 0.148404073832266,
    # known optima for tiny n
    2: 2.0, 3: math.sqrt(3.0), 4: math.sqrt(8.0 / 3.0), 5: math.sqrt(2.0), 6: math.sqrt(2.0),
}


def fallback_ref(n):
    if n in REF_BY_N:
        return REF_BY_N[n]
    ks = sorted(REF_BY_N)
    lo = max([k for k in ks if k < n], default=ks[0])
    hi = min([k for k in ks if k > n], default=ks[-1])
    if lo == hi:
        return REF_BY_N[lo] * (lo / n) ** (1.0 / 3.0)
    t = (math.log(n) - math.log(lo)) / (math.log(hi) - math.log(lo))
    return math.exp(math.log(REF_BY_N[lo]) * (1 - t) + math.log(REF_BY_N[hi]) * t)


def points(x):
    print("POINTS %.6f" % x)
    sys.exit(0)


def main():
    n = int(open(sys.argv[1]).read().split()[0])
    R = None
    try:
        t = open(sys.argv[3]).read().split()
        if t:
            R = float(t[0])
    except Exception:
        R = None
    if R is None or not (R > 0) or not math.isfinite(R):
        R = fallback_ref(n)

    with open(sys.argv[2], 'rb') as f:
        raw = f.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        points(0)  # far larger than any valid output
    toks = raw.split()
    if len(toks) != 1 + 3 * n:
        points(0)
    try:
        vals = [float(t) for t in toks]
    except Exception:
        points(0)
    if not all(math.isfinite(v) for v in vals):
        points(0)
    X = vals[0]
    P = [(vals[1 + 3 * i], vals[2 + 3 * i], vals[3 + 3 * i]) for i in range(n)]
    for (x, y, z) in P:
        if math.sqrt(x * x + y * y + z * z) > 1 + 1e-9:
            points(0)
    # actual minimum pairwise distance (sort by x, prune)
    P.sort()
    best2 = float('inf')
    best = float('inf')
    for i in range(n):
        xi, yi, zi = P[i]
        for j in range(i + 1, n):
            xj, yj, zj = P[j]
            dx = xj - xi
            if dx >= best:
                break
            d2 = dx * dx + (yj - yi) ** 2 + (zj - zi) ** 2
            if d2 < best2:
                best2 = d2
                best = math.sqrt(d2)
    actual = math.sqrt(best2)
    if abs(X - actual) > 1e-6 * max(1.0, abs(actual)):
        points(0)
    if X <= 0:
        points(0)
    L = 60.0 * X / R
    if L <= 60:
        points(max(0.0, L))
    points(min(100.0, 60 + math.log(X / R)))


if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        print("POINTS 0")
