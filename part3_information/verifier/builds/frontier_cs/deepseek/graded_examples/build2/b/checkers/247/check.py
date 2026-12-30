import sys, math

def main():
    if len(sys.argv) < 3:
        print("POINTS 0"); return
    try:
        d = open(sys.argv[1], 'rb').read().split()
        n = int(d[0])
        A = [int(z) for z in d[1:1+n]]
        B = [int(z) for z in d[1+n:1+2*n]]
    except Exception:
        print("POINTS 0"); return
    if len(A) != n or len(B) != n:
        print("POINTS 0"); return
    try:
        toks = open(sys.argv[2], 'rb').read().split()
    except Exception:
        print("POINTS 0"); return
    if not toks:
        print("POINTS 0"); return
    sumA = sum(A); sumB = sum(B)
    if n >= 3:
        solvable = (sumA == sumB)
    elif n == 2:
        states = {tuple(A)}
        a,b = A
        states.add((b-1, a+1))
        solvable = tuple(B) in states
    else:
        solvable = (A == B)

    if toks[0] == b'No':
        if len(toks) != 1:
            print("POINTS 0"); return
        print("POINTS 100" if not solvable else "POINTS 0")
        return
    if toks[0] != b'Yes':
        print("POINTS 0"); return
    if len(toks) < 2:
        print("POINTS 0"); return
    try:
        m = int(toks[1])
    except Exception:
        print("POINTS 0"); return
    if m < 0 or len(toks) != 2 + 2*m:
        print("POINTS 0"); return
    try:
        nums = [int(z) for z in toks[2:]]
    except Exception:
        print("POINTS 0"); return
    if not solvable:
        print("POINTS 0"); return
    x = A[:]
    for k in range(m):
        i = nums[2*k]; j = nums[2*k+1]
        if not (1 <= i < j <= n):
            print("POINTS 0"); return
        a = x[i-1]; b = x[j-1]
        x[i-1] = b - 1
        x[j-1] = a + 1
    if x != B:
        print("POINTS 0"); return
    if m == 0:
        print("POINTS 100"); return
    mstd = 0
    if len(sys.argv) >= 4:
        try:
            with open(sys.argv[3]) as f:
                z = f.read().split()
                if z: mstd = int(z[0])
        except Exception:
            mstd = 0
    if mstd <= 0:
        print("POINTS 0"); return
    Plow = 60.0 * max(0.0, (2.0*mstd - m) / float(mstd))
    if Plow <= 60.0:
        P = max(0.0, Plow)
    else:
        P = min(100.0, 60.0 + math.log(float(mstd) / m))
    P = max(0.0, min(100.0, P))
    print("POINTS %.12f" % P)

main()
