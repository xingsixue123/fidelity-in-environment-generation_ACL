import numpy as np


class _DSU:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        a = self.find(a)
        b = self.find(b)
        if a == b:
            return False
        self.parent[b] = a
        return True


def _edge(value):
    arr = np.asarray(value)
    if arr.shape != (3,) or arr.dtype.kind not in "iuf":
        return None
    vals = arr.astype(float)
    if not np.all(np.isfinite(vals)):
        return None
    u = int(round(vals[0]))
    v = int(round(vals[1]))
    if abs(vals[0] - u) > 1e-8 or abs(vals[1] - v) > 1e-8:
        return None
    return u, v, float(vals[2])


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        n = int(problem["num_nodes"])
        if n < 1:
            return False
        graph_edges = {}
        for item in problem["edges"]:
            e = _edge(item)
            if e is None:
                return False
            u, v, w = e
            if u < 0 or u >= n or v < 0 or v >= n or u == v:
                continue
            pair = (min(u, v), max(u, v))
            graph_edges.setdefault(pair, []).append(w)

        components = _DSU(n)
        for u, v in graph_edges:
            components.union(u, v)
        component_count = len({components.find(v) for v in range(n)})

        raw = solution.get("mst_edges")
        if not isinstance(raw, (list, tuple, np.ndarray)):
            return False
        chosen = []
        for item in raw:
            e = _edge(item)
            if e is None:
                return False
            u, v, w = e
            if u < 0 or u >= n or v < 0 or v >= n or u == v:
                return False
            pair = (min(u, v), max(u, v))
            if pair not in graph_edges:
                return False
            tolerance = 1e-8 * max(1.0, abs(w))
            if not any(abs(w - wt) <= tolerance for wt in graph_edges[pair]):
                return False
            chosen.append((pair[0], pair[1], w))

        if len(chosen) != n - component_count:
            return False
        pairs = [(u, v) for u, v, _ in chosen]
        if pairs != sorted(pairs):
            return False
        dsu = _DSU(n)
        total = 0.0
        for u, v, w in chosen:
            if not dsu.union(u, v):
                return False
            total += w

        best_edges = [(pair[0], pair[1], min(weights)) for pair, weights in graph_edges.items()]
        best_edges.sort(key=lambda e: e[2])
        dsu = _DSU(n)
        optimum = 0.0
        count = 0
        for u, v, w in best_edges:
            if dsu.union(u, v):
                optimum += w
                count += 1
        if count != n - component_count:
            return False
        return abs(total - optimum) <= 1e-7 * max(1.0, abs(optimum))
    except Exception:
        return False
