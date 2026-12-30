#!/usr/bin/env python3
import sys, os, math

def clamp(x):
    return max(0.0, min(100.0, x))

def main():
    try:
        if os.path.getsize(sys.argv[2]) > 50000000:
            print("POINTS 0"); return
    except Exception:
        pass
    if len(sys.argv) < 3:
        print("POINTS 0"); return
    try:
        inp = open(sys.argv[1], errors='replace'); out = open(sys.argv[2], errors='replace')
    except Exception:
        print("POINTS 0"); return
    it = iter(inp.read().split())
    try:
        T = int(next(it))
        scenarios = []
        for _ in range(T):
            N = int(next(it)); M = int(next(it))
            edges = set()
            for _ in range(M):
                A = int(next(it)); B = int(next(it))
                if A > B: A, B = B, A
                edges.add((A, B))
            scenarios.append((N, edges))
    except Exception:
        print("POINTS 0"); return

    ot = out.read().split()
    pos = 0
    scores = []
    for (N, edges) in scenarios:
        try:
            P = int(ot[pos]); pos += 1
            if P < 1 or P > 240:
                print("POINTS 0"); return
            Q = []
            for _ in range(P):
                Q.append(int(ot[pos])); pos += 1
            if any(q != P for q in Q):
                print("POINTS 0"); return
            C = []
            for i in range(P):
                row = []
                for _ in range(Q[i]):
                    row.append(int(ot[pos])); pos += 1
                C.append(row)
        except Exception:
            print("POINTS 0"); return
        # validate entries
        seen = [False]*(N+1)
        for i in range(P):
            for j in range(P):
                v = C[i][j]
                if v < 1 or v > N:
                    print("POINTS 0"); return
                seen[v] = True
        if not all(seen[1:]):
            print("POINTS 0"); return
        realized = set()
        for i in range(P):
            for j in range(P):
                u = C[i][j]
                if i+1 < P:
                    w = C[i+1][j]
                    if u != w:
                        a, b = (u, w) if u < w else (w, u)
                        realized.add((a, b))
                if j+1 < P:
                    w = C[i][j+1]
                    if u != w:
                        a, b = (u, w) if u < w else (w, u)
                        realized.add((a, b))
        if realized != edges:
            print("POINTS 0"); return
        K = P
        a = 1.5 * N
        L = 60.0 * max(0.0, (6.0 - K/float(N)) / 4.5)
        if L <= 60.0:
            sc = L
        else:
            r = a / K
            sc = min(100.0, 60.0 + math.log(r))
        scores.append(clamp(sc))
    if not scores:
        print("POINTS 0"); return
    P = sum(scores)/len(scores)
    print("POINTS %.10f" % clamp(P))

if __name__ == '__main__':
    try:
        main()
    except Exception:
        print("POINTS 0")
