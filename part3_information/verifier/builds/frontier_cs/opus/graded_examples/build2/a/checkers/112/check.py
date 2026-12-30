#!/usr/bin/env python3
"""Checker for 112 SphereSpread.
usage: check.py <input> <contestant output> <reference file>
Reference file: a single real number R (the stored reference minimum distance)."""
import sys, os, math, re

MAX_BYTES = 2 * 1024 * 1024  # a valid output is ~60-150 KB; anything bigger is rejected
NUM_RE = re.compile(r'^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$')

# Stored reference distances (same values as ref/<case>.ref), used only if the ref file is missing.
FALLBACK_R = {1000: 0.105173629327094, 999: 0.106079338378147, 998: 0.105390442144341,
              997: 0.105709182611828, 996: 0.105833563933514, 995: 0.105842245854340,
              994: 0.105696276475355, 993: 0.106403442484219, 992: 0.106341402758201,
              991: 0.106222361759446, 990: 0.106563869731213, 123: 0.310910750922602,
              234: 0.227764848449158, 345: 0.181589030877047, 456: 0.158766255564486,
              567: 0.143062578122276, 678: 0.130011073386804, 789: 0.118533858296704,
              890: 0.112044825817843, 527: 0.148404073832266}


def finish(points, msg=""):
    if msg:
        print(msg)
    if not (points == points) or points < 0:
        points = 0.0
    points = min(100.0, max(0.0, points))
    print("POINTS %.6f" % points)
    sys.exit(0)


def parse_num(tok):
    if not NUM_RE.match(tok):
        return None
    try:
        v = float(tok)
    except ValueError:
        return None
    if not math.isfinite(v):
        return None
    return v


def main():
    if len(sys.argv) < 4:
        finish(0.0, "usage error")
    try:
        n = int(open(sys.argv[1]).read().split()[0])
    except Exception:
        finish(0.0, "cannot read input")
    R = None
    try:
        toks = open(sys.argv[3]).read().split()
        if toks:
            R = float(toks[0])
    except Exception:
        R = None
    if R is None or not (R > 0) or not math.isfinite(R):
        R = FALLBACK_R.get(n, 3.4 / math.sqrt(n))

    try:
        if os.path.getsize(sys.argv[2]) > MAX_BYTES:
            finish(0.0, "output too large")
        with open(sys.argv[2], 'rb') as f:
            data = f.read(MAX_BYTES + 1)
        text = data.decode('ascii')
    except Exception:
        finish(0.0, "cannot read output (non-ASCII?)")
    toks = text.split()
    if len(toks) < 1 + 3 * n:
        finish(0.0, "too few numbers: got %d, need %d" % (len(toks), 1 + 3 * n))
    if len(toks) > 1 + 3 * n:
        finish(0.0, "extra data after the %d points" % n)
    vals = []
    for t in toks:
        v = parse_num(t)
        if v is None:
            finish(0.0, "not a finite real number: %r" % t[:40])
        vals.append(v)
    X = vals[0]
    xs = vals[1::3]; ys = vals[2::3]; zs = vals[3::3]
    for i in range(n):
        r2 = xs[i] * xs[i] + ys[i] * ys[i] + zs[i] * zs[i]
        if r2 > 1.0 + 1e-9:
            finish(0.0, "point %d outside the unit sphere (|p|^2=%.12g)" % (i + 1, r2))
    best = float('inf')
    for i in range(n):
        xi, yi, zi = xs[i], ys[i], zs[i]
        for j in range(i + 1, n):
            dx = xi - xs[j]; dy = yi - ys[j]; dz = zi - zs[j]
            d2 = dx * dx + dy * dy + dz * dz
            if d2 < best:
                best = d2
    D = math.sqrt(best)
    if abs(X - D) > 1e-6 * max(1.0, abs(D)):
        finish(0.0, "claimed min_dist %.12g does not match actual %.12g" % (X, D))
    if X <= 0:
        finish(0.0, "zero minimum distance")
    L = 60.0 * X / R
    if L <= 60.0:
        P = max(0.0, L)
    else:
        P = min(100.0, 60.0 + math.log(X / R))
    finish(P, "ok: n=%d X=%.12g actual=%.12g R=%.12g" % (n, X, D, R))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:  # never crash
        print("checker error: %r" % (e,))
        print("POINTS 0")
