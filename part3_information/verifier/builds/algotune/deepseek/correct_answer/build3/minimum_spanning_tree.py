import numpy as np


class _DSU:
    def __init__(self, n):
        self.p = list(range(n))
        self.r = [0] * n

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return False
        if self.r[a] < self.r[b]:
            a, b = b, a
        self.p[b] = a
        if self.r[a] == self.r[b]:
            self.r[a] += 1
        return True


def _min_weight(n, edges):
    d = _DSU(n)
    total = 0.0
    used = 0
    for u, v, w in sorted(edges, key=lambda e: e[2]):
        if d.union(u, v):
            total += w
            used += 1
            if used == n - 1:
                break
    return total, used


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        n = int(problem['num_nodes'])
        raw = problem['edges']
        if n < 0:
            return False
        edges = []
        lookup = {}
        for e in raw:
            if len(e) != 3:
                return False
            u, v = int(e[0]), int(e[1])
            w = float(e[2])
            if not (0 <= u < n and 0 <= v < n and u != v) or not np.isfinite(w):
                return False
            edges.append((u, v, w))
            lookup[(min(u, v), max(u, v))] = w
        try:
            opt, _used = _min_weight(n, edges)
            comp_dsu = _DSU(n)
            for u, v, _w in edges:
                comp_dsu.union(u, v)
            n_comp = len({comp_dsu.find(i) for i in range(n)})
            expected_edges = n - n_comp
        except Exception:
            return False
        mst = solution['mst_edges']
        if not isinstance(mst, (list, tuple)) or len(mst) != expected_edges:
            return False
        d = _DSU(n)
        total = 0.0
        normalized = []
        for e in mst:
            if not isinstance(e, (list, tuple)) or len(e) != 3:
                return False
            u, v = int(e[0]), int(e[1])
            w = float(e[2])
            if not (0 <= u < n and 0 <= v < n and u != v) or not np.isfinite(w):
                return False
            key = (min(u, v), max(u, v))
            if key not in lookup:
                return False
            if abs(w - lookup[key]) > 1e-6 * (1.0 + abs(lookup[key])):
                return False
            if not d.union(u, v):
                return False
            total += w
            normalized.append(key)
        if len(set(normalized)) != len(normalized):
            return False
        if len({d.find(i) for i in range(n)}) != n_comp:
            return False
        if normalized != sorted(normalized):
            return False
        return total <= opt + 1e-6 * (1.0 + abs(opt))
    except Exception:
        return False
