import math
import numbers

import numpy as np


def _is_int(x):
    return isinstance(x, (int, np.integer)) and not isinstance(x, (bool, np.bool_))


def _is_num(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, (bool, np.bool_))


class _DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        p = self.p
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[ra] = rb
        return True


def is_solution(problem, solution) -> bool:
    try:
        N = int(problem["num_nodes"])
        edges = problem["edges"]
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        sol = solution["mst_edges"]
        # plain Python containers are required (no numpy arrays inside / as the list)
        if not isinstance(sol, (list, tuple)):
            return False

        # ---- reference: connected components and MST weight (Kruskal)
        best = {}   # unordered pair -> list of weights present in the input
        for e in edges:
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if u == v:
                continue
            key = (u, v) if u < v else (v, u)
            best.setdefault(key, []).append(w)
        order = sorted(((min(ws), k) for k, ws in best.items()), key=lambda t: t[0])
        dsu = _DSU(N)
        mst_weight = []
        n_tree = 0
        for w, (u, v) in order:
            if dsu.union(u, v):
                mst_weight.append(w)
                n_tree += 1
        mst_total = math.fsum(mst_weight)

        # ---- candidate
        if len(sol) != n_tree:
            return False
        dsu2 = _DSU(N)
        seen = set()
        weights = []
        for e in sol:
            if not isinstance(e, (list, tuple)) or len(e) != 3:
                return False
            u, v, w = e
            if not (_is_int(u) and _is_int(v) and _is_num(w)):
                return False
            u, v, w = int(u), int(v), float(w)
            if not (0 <= u < N and 0 <= v < N) or u == v or not math.isfinite(w):
                return False
            key = (u, v) if u < v else (v, u)
            if key in seen:
                return False
            seen.add(key)
            ws = best.get(key)
            if ws is None:
                return False
            if not any(abs(w - x) <= 1e-9 * max(1.0, abs(x)) for x in ws):
                return False
            if not dsu2.union(u, v):  # cycle
                return False
            weights.append(w)
        # same number of edges as a spanning forest, acyclic => spans every component of the graph
        total = math.fsum(weights)
        return bool(abs(total - mst_total) <= 1e-9 * max(1.0, abs(mst_total)))
    except Exception:
        return False
