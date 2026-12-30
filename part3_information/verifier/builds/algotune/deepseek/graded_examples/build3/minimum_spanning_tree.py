import numpy as np


class _DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[rb] = ra
        return True


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        raw_edges = problem["edges"]
        if n < 1 or not isinstance(raw_edges, (list, tuple)):
            return False
        edges = []
        weight_of = {}
        dsu_all = _DSU(n)
        for e in raw_edges:
            if not isinstance(e, (list, tuple)) or len(e) != 3:
                return False
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if u == v or u < 0 or v < 0 or u >= n or v >= n:
                continue
            key = (min(u, v), max(u, v))
            edges.append((key[0], key[1], w))
            if key in weight_of:
                weight_of[key] = min(weight_of[key], w)
            else:
                weight_of[key] = w
            dsu_all.union(key[0], key[1])
        comps = len({dsu_all.find(i) for i in range(n)})
        need = n - comps

        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        mst = solution["mst_edges"]
        if not isinstance(mst, (list, tuple)):
            return False
        if len(mst) != need:
            return False

        chosen = []
        for e in mst:
            # The documented format is a plain [u, v, weight] list.
            if not isinstance(e, (list, tuple)) or len(e) != 3:
                return False
            u, v, w = e[0], e[1], e[2]
            if isinstance(u, (bool, np.bool_)) or isinstance(v, (bool, np.bool_)):
                return False
            if int(u) != u or int(v) != v:
                return False
            u, v, w = int(u), int(v), float(w)
            if u < 0 or v < 0 or u >= n or v >= n or u == v:
                return False
            key = (min(u, v), max(u, v))
            if key not in weight_of:
                return False
            if abs(w - weight_of[key]) > 1e-9 * max(1.0, abs(weight_of[key])):
                return False
            chosen.append((key, w))
        # Sorted by (u, v), as required by the task.
        keys = [c[0] for c in chosen]
        if keys != sorted(keys):
            return False
        if len(set(keys)) != len(keys):
            return False

        dsu = _DSU(n)
        total = 0.0
        for (u, v), w in chosen:
            if not dsu.union(u, v):
                return False
            total += w
        if len({dsu.find(i) for i in range(n)}) != comps:
            return False

        # Kruskal optimum.
        dsu2 = _DSU(n)
        opt = 0.0
        cnt = 0
        for u, v, w in sorted(edges, key=lambda x: x[2]):
            if dsu2.union(u, v):
                opt += w
                cnt += 1
        if cnt != need:
            return False
        return bool(abs(total - opt) <= 1e-9 * max(1.0, abs(opt)))
    except Exception:
        return False
