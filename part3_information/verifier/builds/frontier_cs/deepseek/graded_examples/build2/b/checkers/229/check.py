import sys, bisect, math

def main():
    if len(sys.argv) < 3:
        print("POINTS 0"); return
    try:
        data = open(sys.argv[1], 'rb').read().split()
        n = int(data[0]); x = int(data[1])
        t = [int(z) for z in data[2:2+n]]
    except Exception:
        print("POINTS 0"); return
    if len(t) != n:
        print("POINTS 0"); return
    try:
        toks = open(sys.argv[2], 'rb').read().split()
    except Exception:
        print("POINTS 0"); return
    if len(toks) != 31:
        print("POINTS 0"); return
    try:
        claimed = int(toks[0])
        ops = []
        for k in range(10):
            l = int(toks[1+3*k]); r = int(toks[2+3*k]); d = int(toks[3+3*k])
            ops.append((l,r,d))
    except Exception:
        print("POINTS 0"); return
    arr = t[:]
    for (l,r,d) in ops:
        if not (1 <= l <= r <= n): print("POINTS 0"); return
        if not (-x <= d <= x): print("POINTS 0"); return
        for i in range(l-1, r):
            arr[i] += d
    tails = []
    for v in arr:
        i = bisect.bisect_left(tails, v)
        if i == len(tails): tails.append(v)
        else: tails[i] = v
    L = len(tails)
    if claimed != L:
        print("POINTS 0"); return
    Plow = 100.0 * L / n
    if Plow <= 60.0:
        P = max(0.0, Plow)
    else:
        a = 0.6 * n
        if L == 0 or a <= 0:
            P = 100.0
        else:
            P = min(100.0, 60.0 + math.log(L / a))
    P = max(0.0, min(100.0, P))
    print("POINTS %.12f" % P)

main()
