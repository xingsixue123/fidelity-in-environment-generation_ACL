#!/usr/bin/env python3
import sys, os, math

def clamp(x):
    return max(0.0, min(100.0, x))

def main():
    try:
        if os.path.getsize(sys.argv[2]) > 5000000:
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
        n = int(inp.read().split()[0])
    except Exception:
        print("POINTS 0"); return

    toks = out.read().split()
    if len(toks) != 1 + 3*n:
        print("POINTS 0"); return
    try:
        vals = [float(t) for t in toks]
    except Exception:
        print("POINTS 0"); return
    for v in vals:
        if not math.isfinite(v):
            print("POINTS 0"); return
    claimed = vals[0]
    pts = []
    for i in range(n):
        x = vals[1+3*i]; y = vals[2+3*i]; z = vals[3+3*i]
        norm2 = x*x + y*y + z*z
        if norm2 > (1.0 + 1e-9) * (1.0 + 1e-9):
            print("POINTS 0"); return
        pts.append((x, y, z))
    # actual minimum pairwise distance
    D = float('inf')
    for i in range(n):
        xi, yi, zi = pts[i]
        for j in range(i+1, n):
            xj, yj, zj = pts[j]
            dx = xi-xj; dy = yi-yj; dz = zi-zj
            d2 = dx*dx + dy*dy + dz*dz
            if d2 < D:
                D = d2
    D = math.sqrt(D)
    diff = abs(claimed - D)
    if diff > 1e-6 and diff > 1e-6 * max(1.0, abs(claimed), abs(D)):
        print("POINTS 0"); return
    X = claimed

    R = 0.0
    if len(sys.argv) >= 4:
        try:
            R = float(open(sys.argv[3], errors='replace').read().split()[0])
        except Exception:
            R = 0.0
    if not math.isfinite(R) or R <= 0:
        # fall back to the asymptotic surface-packing estimate
        R = math.sqrt(8.0*math.pi/(math.sqrt(3.0)*max(n,1)))
    if X <= 0:
        print("POINTS 0"); return
    L = 60.0 * X / R
    if L <= 60.0:
        P = max(0.0, L)
    else:
        P = min(100.0, 60.0 + math.log(X / R))
    print("POINTS %.10f" % clamp(P))

if __name__ == '__main__':
    try:
        main()
    except Exception:
        print("POINTS 0")
