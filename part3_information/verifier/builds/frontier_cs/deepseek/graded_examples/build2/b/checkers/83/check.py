import sys, math

def main():
    if len(sys.argv) < 3:
        print("POINTS 0"); return
    try:
        d = open(sys.argv[1], 'rb').read().split()
        n = int(d[0])
    except Exception:
        print("POINTS 0"); return
    if n < 1:
        print("POINTS 0"); return
    try:
        toks = open(sys.argv[2], 'rb').read().split()
    except Exception:
        print("POINTS 0"); return
    if len(toks) != n:
        print("POINTS 0"); return
    try:
        f = [int(z) for z in toks]
    except Exception:
        print("POINTS 0"); return
    del toks
    for v in f:
        if v != 1 and v != -1:
            print("POINTS 0"); return
    if f[0] != 1:
        print("POINTS 0"); return
    # smallest prime factor
    spf = list(range(n+1))
    if n >= 1:
        spf[0] = 0
    i = 2
    while i*i <= n:
        if spf[i] == i:
            for j in range(i*i, n+1, i):
                if spf[j] == j:
                    spf[j] = i
        i += 1
    for v in range(2, n+1):
        p = spf[v]
        if f[v-1] != f[p-1] * f[v//p - 1]:
            print("POINTS 0"); return
    pref = 0; M = 0
    for v in f:
        pref += v
        if abs(pref) > M: M = abs(pref)
    R = 0
    if len(sys.argv) >= 4:
        try:
            z = open(sys.argv[3]).read().split()
            if z: R = float(z[0])
        except Exception:
            R = 0
    if not (R > 0):
        print("POINTS 0"); return
    if M == 0:
        print("POINTS 100"); return
    Plow = 60.0 * R / M
    if Plow <= 60.0:
        P = max(0.0, Plow)
    else:
        P = min(100.0, 60.0 + math.log(R / M))
    P = max(0.0, min(100.0, P))
    print("POINTS %.12f" % P)

main()
