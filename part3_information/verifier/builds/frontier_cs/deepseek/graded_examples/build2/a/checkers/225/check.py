#!/usr/bin/env python3
import sys, math, random
from array import array

MASK = (1 << 64) - 1

def fail():
    print("POINTS 0")
    sys.exit(0)

def ints_from(path, max_token=1000):
    with open(path, 'rb') as f:
        tail = b''
        while True:
            data = f.read(1 << 20)
            if not data:
                if tail:
                    if len(tail) > max_token:
                        raise ValueError('long token')
                    for x in tail.split():
                        if len(x) > max_token:
                            raise ValueError('long token')
                        yield int(x)
                break
            data = tail + data
            k = max(data.rfind(b' '), data.rfind(b'\n'), data.rfind(b'\r'), data.rfind(b'\t'))
            if k < 0:
                if len(data) > max_token:
                    raise ValueError('long token')
                tail = data
                continue
            part = data[:k]
            tail = data[k + 1:]
            for x in part.split():
                if len(x) > max_token:
                    raise ValueError('long token')
                yield int(x)

def main():
    if len(sys.argv) < 3:
        fail()
    inp, outp = sys.argv[1], sys.argv[2]
    try:
        with open(inp, 'r', errors='replace') as f:
            toks = f.read().split()
        it = iter(toks)
        n = int(next(it)); q = int(next(it))
        if n < 1 or n > 4096 or q < 1 or q > 65536:
            fail()
        a = [int(next(it)) for _ in range(n)]
        queries = [(int(next(it)), int(next(it))) for _ in range(q)]
    except Exception:
        fail()
    if sorted(a) != list(range(1, n + 1)):
        fail()

    random.seed(987654321)
    h1 = [0] * (n + 1)
    h2 = [0] * (n + 1)
    for v in range(1, n + 1):
        h1[v] = random.getrandbits(64)
        h2[v] = random.getrandbits(64)
    pref1 = [0] * (n + 1)
    pref2 = [0] * (n + 1)
    s1 = s2 = 0
    for i, v in enumerate(a, 1):
        s1 = (s1 + h1[v]) & MASK
        s2 = (s2 + h2[v]) & MASK
        pref1[i] = s1
        pref2[i] = s2

    try:
        gen = ints_from(outp)
        B = next(gen)
    except Exception:
        fail()
    if B < n or B > 2200000:
        fail()
    m = B - n
    minv = array('H', [0]) * (B + 1)
    maxv = array('H', [0]) * (B + 1)
    sz = array('H', [0]) * (B + 1)
    H1 = array('Q', [0]) * (B + 1)
    H2 = array('Q', [0]) * (B + 1)
    for i, v in enumerate(a, 1):
        minv[i] = v; maxv[i] = v; sz[i] = 1
        H1[i] = h1[v]; H2[i] = h2[v]
    cur = n
    try:
        for _ in range(m):
            u = next(gen); v = next(gen)
            if u < 1 or v < 1 or u > cur or v > cur:
                fail()
            if maxv[u] >= minv[v]:
                fail()
            cur += 1
            minv[cur] = minv[u]
            maxv[cur] = maxv[v]
            sz[cur] = sz[u] + sz[v]
            H1[cur] = (H1[u] + H1[v]) & MASK
            H2[cur] = (H2[u] + H2[v]) & MASK
        ks = [0] * q
        for i in range(q):
            k = next(gen)
            if k < 1 or k > B:
                fail()
            ks[i] = k
    except SystemExit:
        raise
    except Exception:
        fail()

    for idx, (l, r) in enumerate(queries):
        k = ks[idx]
        if sz[k] != r - l + 1:
            fail()
        z1 = (pref1[r] - pref1[l - 1]) & MASK
        z2 = (pref2[r] - pref2[l - 1]) & MASK
        if H1[k] != z1 or H2[k] != z2:
            fail()

    T = B
    if T <= 0:
        print("POINTS 100")
        return
    P_low = 100.0 * (1.0 - T / 2200000.0)
    if P_low <= 60.0:
        P = max(0.0, P_low)
    else:
        P = min(100.0, 60.0 + math.log(880000.0 / T))
    P = max(0.0, min(100.0, P))
    print("POINTS %.10f" % P)

if __name__ == '__main__':
    main()
