#!/usr/bin/env python3
import sys, math

def fail():
    print("POINTS 0")
    sys.exit(0)

def main():
    if len(sys.argv) < 4:
        fail()
    inp, outp, refp = sys.argv[1], sys.argv[2], sys.argv[3]
    try:
        with open(inp, 'r', errors='replace') as f:
            toks = f.read().split()
        n = int(toks[0])
    except Exception:
        fail()
    if n < 2 or n > 1000:
        fail()

    # read reference distance
    R = None
    try:
        with open(refp, 'r', errors='replace') as f:
            s = f.read().split()
        if s:
            R = float(s[0])
    except Exception:
        R = None

    # Parse output: first line claimed distance, then n lines of triples.
    def readline_cap(f, cap=100000):
        line = f.readline(cap + 1)
        if len(line) > cap:
            while True:
                more = f.readline(1 << 20)
                if not more or more.endswith('\n'):
                    break
            raise ValueError('long line')
        return line
    try:
        with open(outp, 'r', errors='replace') as f:
            first = readline_cap(f)
            claim = float(first.split()[0])
            pts = []
            for _ in range(n):
                line = readline_cap(f)
                if not line:
                    fail()
                parts = line.split()
                if len(parts) < 3:
                    fail()
                x = float(parts[0]); y = float(parts[1]); z = float(parts[2])
                pts.append((x, y, z))
            rest = f.read(1_000_001)
            if len(rest) > 1_000_000 or rest.strip() != '':
                fail()
    except SystemExit:
        raise
    except Exception:
        fail()

    if not math.isfinite(claim) or claim < 0:
        fail()

    lim = (1.0 + 1e-9) ** 2
    for (x, y, z) in pts:
        if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
            fail()
        if x * x + y * y + z * z > lim + 1e-12:
            fail()

    # actual minimum pairwise squared distance
    best2 = float('inf')
    for i in range(n):
        xi, yi, zi = pts[i]
        for j in range(i + 1, n):
            xj, yj, zj = pts[j]
            dx = xi - xj; dy = yi - yj; dz = zi - zj
            d2 = dx * dx + dy * dy + dz * dz
            if d2 < best2:
                best2 = d2
    actual = math.sqrt(best2) if best2 != float('inf') else 0.0

    # claimed value must match actual within abs or rel 1e-6
    if abs(claim - actual) > 1e-6 * max(1.0, abs(actual)):
        fail()

    X = claim
    if R is None or not math.isfinite(R) or R <= 0:
        fail()
    if X == 0:
        print("POINTS 0")
        return
    L = 60.0 * X / R
    if L <= 60.0:
        P = L
    else:
        P = min(100.0, 60.0 + math.log(X / R))
    if P < 0: P = 0.0
    if P > 100: P = 100.0
    print("POINTS %.10f" % P)

if __name__ == '__main__':
    main()
