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

def validate_map(N, edges, it):
    try:
        K = next(it)
    except StopIteration:
        return None
    if K < 1 or K > 240:
        return None
    Q = []
    for _ in range(K):
        try:
            Q.append(next(it))
        except StopIteration:
            return None
    if any(q != K for q in Q):
        return None
    grid = []
    for _ in range(K):
        row = []
        for _ in range(K):
            try:
                v = next(it)
            except StopIteration:
                return None
            if v < 1 or v > N:
                return None
            row.append(v)
        grid.append(row)
    seen = [False] * (N + 1)
    for row in grid:
        for v in row:
            seen[v] = True
    for v in range(1, N + 1):
        if not seen[v]:
            return None
    E = set()
    for a, b in edges:
        if a > b:
            a, b = b, a
        E.add((a, b))
    present = set()
    for i in range(K):
        for j in range(K):
            u = grid[i][j]
            if i + 1 < K:
                v = grid[i + 1][j]
                if u != v:
                    a, b = (u, v) if u < v else (v, u)
                    if (a, b) not in E:
                        return None
                    present.add((a, b))
            if j + 1 < K:
                v = grid[i][j + 1]
                if u != v:
                    a, b = (u, v) if u < v else (v, u)
                    if (a, b) not in E:
                        return None
                    present.add((a, b))
    for e in E:
        if e not in present:
            return None
    return K

def score(N, K):
    a = 1.5 * N
    L = 60.0 * max(0.0, (6.0 - K / N) / 4.5)
    if K <= 0:
        return 100.0
    if L <= 60.0:
        P = L
    else:
        P = min(100.0, 60.0 + math.log(a / K))
    return max(0.0, min(100.0, P))

def main():
    if len(sys.argv) < 4:
        fail()
    inp, outp = sys.argv[1], sys.argv[2]
    try:
        it = ints_from(inp)
        T = next(it)
        scen = []
        for _ in range(T):
            N = next(it); M = next(it)
            edges = []
            for _ in range(M):
                a = next(it); b = next(it)
                edges.append((a, b))
            scen.append((N, edges))
    except Exception:
        fail()
    if T <= 0:
        fail()
    try:
        ito = ints_from(outp)
        scores = []
        for N, edges in scen:
            K = validate_map(N, edges, ito)
            if K is None:
                fail()
            scores.append(score(N, K))
    except SystemExit:
        raise
    except Exception:
        fail()
    P = sum(scores) / len(scores)
    print("POINTS %.10f" % P)

if __name__ == '__main__':
    main()
