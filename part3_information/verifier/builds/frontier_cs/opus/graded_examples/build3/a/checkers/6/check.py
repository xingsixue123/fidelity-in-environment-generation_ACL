#!/usr/bin/env python3
# Checker for problem 6 (World Map).
import sys, math


def points(x):
    print("POINTS %.6f" % x)
    sys.exit(0)


def score_K(K, N):
    if K == 0:
        return 100.0
    L = 60.0 * max(0.0, (6.0 - K / N) / 4.5)
    if L <= 60:
        return L
    return min(100.0, 60 + math.log(1.5 * N / K))


def main():
    inp = list(map(int, open(sys.argv[1]).read().split()))
    pos = 0
    T = inp[pos]; pos += 1
    scen = []
    for _ in range(T):
        N, M = inp[pos], inp[pos + 1]; pos += 2
        pairs = []
        for i in range(M):
            pairs.append((inp[pos], inp[pos + 1])); pos += 2
        scen.append((N, M, pairs))

    with open(sys.argv[2], 'rb') as f:
        raw = f.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        points(0)  # far larger than any valid output
    try:
        vals = [int(t) for t in raw.split()]
    except Exception:
        points(0)
    q = 0
    scores = []
    for (N, M, pairs) in scen:
        if q >= len(vals):
            points(0)
        K = vals[q]; q += 1
        if K < 1 or K > 240:
            points(0)
        if q + K > len(vals):
            points(0)
        if any(v != K for v in vals[q:q + K]):
            points(0)
        q += K
        if q + K * K > len(vals):
            points(0)
        C = [vals[q + i * K:q + (i + 1) * K] for i in range(K)]
        q += K * K
        adj = set()
        for a, b in pairs:
            adj.add((min(a, b), max(a, b)))
        seen_col = set()
        seen_adj = set()
        for i in range(K):
            row = C[i]
            for j in range(K):
                c = row[j]
                if c < 1 or c > N:
                    points(0)
                seen_col.add(c)
                if j + 1 < K:
                    d = row[j + 1]
                    if d != c:
                        e = (min(c, d), max(c, d))
                        if e not in adj:
                            points(0)
                        seen_adj.add(e)
                if i + 1 < K:
                    d = C[i + 1][j]
                    if d != c:
                        e = (min(c, d), max(c, d))
                        if e not in adj:
                            points(0)
                        seen_adj.add(e)
        if len(seen_col) != N or seen_adj != adj:
            points(0)
        scores.append(score_K(K, N))
    if q != len(vals):
        points(0)
    points(min(scores))


if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        print("POINTS 0")
