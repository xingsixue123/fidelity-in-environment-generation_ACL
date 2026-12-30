import numpy as np


class _DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        p = self.p
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[ra] = rb
        return True


def _as_int(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)) and np.isfinite(v) and float(v) == round(float(v)):
        return int(v)
    return None


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        edges = [(int(e[0]), int(e[1]), float(e[2])) for e in problem["edges"]]
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        sol = solution["mst_edges"]
        if sol is None or isinstance(sol, (str, bytes, dict)):
            return False
        sol = list(sol.tolist()) if isinstance(sol, np.ndarray) else list(sol)
        # minimum spanning forest weight and component count of the input graph (Kruskal)
        dsu = _DSU(n)
        mst_w = 0.0
        cnt = 0
        for u, v, w in sorted(edges, key=lambda e: e[2]):
            if u != v and dsu.union(u, v):
                mst_w += w
                cnt += 1
        # index problem edges by endpoints
        avail = {}
        for u, v, w in edges:
            avail.setdefault((min(u, v), max(u, v)), []).append(w)
        if len(sol) != cnt:
            return False
        dsu2 = _DSU(n)
        total = 0.0
        for e in sol:
            if isinstance(e, (str, bytes, dict)) or len(e) != 3:
                return False
            u, v = _as_int(e[0]), _as_int(e[1])
            if u is None or v is None or isinstance(e[2], (str, bytes, bool, np.bool_)):
                return False
            w = float(e[2])
            if not (0 <= u < n and 0 <= v < n) or u == v or not np.isfinite(w):
                return False
            key = (min(u, v), max(u, v))
            cand = avail.get(key)
            if not cand:
                return False
            hit = None
            for i, cw in enumerate(cand):
                if abs(cw - w) <= 1e-9 * max(1.0, abs(cw)):
                    hit = i
                    break
            if hit is None:
                return False
            total += cand.pop(hit)
            if not dsu2.union(u, v):  # cycle
                return False
        return bool(abs(total - mst_w) <= 1e-9 * max(1.0, abs(mst_w)))
    except Exception:
        return False
