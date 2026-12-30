#!/usr/bin/env python3
import sys, math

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

def validate(N, parents, it):
    try:
        K = next(it)
    except StopIteration:
        return None
    if K < 1 or K > 4 * N:
        return None
    base = N + 1
    roads = set()
    deg = [0] * (N + 1)
    for idx, p in enumerate(parents, start=2):
        if p < 1 or p > N:
            return None
        u, v = p, idx
        deg[u] += 1; deg[v] += 1
        a, b = (u, v) if u < v else (v, u)
        roads.add(a * base + b)
    leaves = [i for i in range(1, N + 1) if deg[i] == 1]
    L = len(leaves)
    if L >= 2:
        for i in range(L):
            u = leaves[i]; v = leaves[(i + 1) % L]
            a, b = (u, v) if u < v else (v, u)
            roads.add(a * base + b)
    need = set(roads)
    X = [None] * (K + 1)
    vert = [0] * (N + 1)
    for i in range(1, K + 1):
        try:
            s = next(it)
        except StopIteration:
            return None
        if s < 0 or s > 4:
            return None
        if s == 0:
            X[i] = ()
            continue
        arr = []
        se = set()
        for _ in range(s):
            try:
                v = next(it)
            except StopIteration:
                return None
            if v < 1 or v > N or v in se:
                return None
            se.add(v); arr.append(v); vert[v] += 1
        X[i] = tuple(arr)
        for a in range(s):
            u = arr[a]
            for b in range(a + 1, s):
                v = arr[b]
                aa, bb = (u, v) if u < v else (v, u)
                key = aa * base + bb
                if key in need:
                    need.discard(key)
    if need:
        return None
    par = list(range(K + 1))
    rnk = [0] * (K + 1)
    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    ecnt = [0] * (N + 1)
    for _ in range(K - 1):
        try:
            a = next(it); b = next(it)
        except StopIteration:
            return None
        if a < 1 or a > K or b < 1 or b > K or a == b:
            return None
        ra = find(a); rb = find(b)
        if ra == rb:
            return None
        if rnk[ra] < rnk[rb]:
            ra, rb = rb, ra
        par[rb] = ra
        if rnk[ra] == rnk[rb]:
            rnk[ra] += 1
        sa = X[a]; sb = X[b]
        setb = set(sb)
        for v in sa:
            if v in setb:
                ecnt[v] += 1
    if K > 1:
        r = find(1)
        for i in range(2, K + 1):
            if find(i) != r:
                return None
    for j in range(1, N + 1):
        if vert[j] == 0 or ecnt[j] != vert[j] - 1:
            return None
    return K

def main():
    if len(sys.argv) < 3:
        fail()
    inp, outp = sys.argv[1], sys.argv[2]
    try:
        it = ints_from(inp)
        N = next(it)
        if N < 4 or N > 100000:
            fail()
        parents = [next(it) for _ in range(N - 1)]
    except Exception:
        fail()
    try:
        ito = ints_from(outp)
        K = validate(N, parents, ito)
    except SystemExit:
        raise
    except Exception:
        fail()
    if K is None:
        fail()
    if K <= 0:
        print("POINTS 100")
        return
    a = 3.0 * N
    L = 60.0 * max(0.0, (5.0 * N - K) / (2.0 * N))
    if L <= 60.0:
        P = L
    else:
        P = min(100.0, 60.0 + math.log(a / K))
    P = max(0.0, min(100.0, P))
    print("POINTS %.10f" % P)

if __name__ == '__main__':
    main()
