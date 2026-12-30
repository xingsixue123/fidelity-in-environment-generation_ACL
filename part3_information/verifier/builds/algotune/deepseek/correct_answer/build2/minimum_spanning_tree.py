import numpy as np


class _DSU:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n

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
        if self.rank[a] < self.rank[b]:
            a, b = b, a
        self.parent[b] = a
        if self.rank[a] == self.rank[b]:
            self.rank[a] += 1
        return True


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        input_edges = problem["edges"]
        if n < 0:
            return False

        weight_lookup = {}
        parsed_edges = []
        for edge in input_edges:
            if len(edge) < 3:
                return False
            u = int(edge[0])
            v = int(edge[1])
            w = float(edge[2])
            if u != edge[0] or v != edge[1]:
                return False
            if u < 0 or u >= n or v < 0 or v >= n:
                return False
            parsed_edges.append((u, v, w))
            if u != v:
                key = (min(u, v), max(u, v))
                weight_lookup.setdefault(key, []).append(w)

        reference_dsu = _DSU(n)
        reference_weight = 0.0
        reference_count = 0
        for u, v, w in sorted(parsed_edges, key=lambda item: item[2]):
            if u != v and reference_dsu.union(u, v):
                reference_weight += w
                reference_count += 1

        mst = solution["mst_edges"]
        if not isinstance(mst, (list, tuple)):
            return False
        entries = []
        raw_order = []
        normalized_order = []
        for edge in mst:
            if not isinstance(edge, (list, tuple)) or len(edge) < 3:
                return False
            u = int(edge[0])
            v = int(edge[1])
            w = float(edge[2])
            if u != edge[0] or v != edge[1]:
                return False
            if u < 0 or u >= n or v < 0 or v >= n or u == v:
                return False
            if not np.isfinite(w):
                return False
            key = (min(u, v), max(u, v))
            if key not in weight_lookup:
                return False
            if not any(abs(w - candidate) <= 1e-8 * max(1.0, abs(candidate)) for candidate in weight_lookup[key]):
                return False
            raw_order.append((u, v))
            normalized_order.append(key)
            entries.append((u, v, w))

        if len(entries) != reference_count:
            return False
        if raw_order != sorted(raw_order) and normalized_order != sorted(normalized_order):
            return False

        dsu = _DSU(n)
        total = 0.0
        for u, v, w in entries:
            if not dsu.union(u, v):
                return False
            total += w
        if abs(total - reference_weight) > 1e-7 * max(1.0, abs(reference_weight)):
            return False
        return True
    except Exception:
        return False
