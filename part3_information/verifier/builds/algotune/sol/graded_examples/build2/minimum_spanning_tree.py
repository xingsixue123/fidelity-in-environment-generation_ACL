import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem['num_nodes'])
        raw = solution['mst_edges']
        if not isinstance(raw, (list, tuple)) or any(isinstance(e, np.ndarray) for e in raw):
            return False
        available = {}
        for u, v, w in problem['edges']:
            available[(min(u, v), max(u, v))] = float(w)
        parent = list(range(n))
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        def union(a, b):
            a, b = find(a), find(b)
            if a == b:
                return False
            parent[a] = b
            return True
        best = 0.0
        for (u, v), w in sorted(available.items(), key=lambda item: item[1]):
            if union(u, v):
                best += w
        components = len({find(i) for i in range(n)})
        parent = list(range(n))
        total = 0.0
        if len(raw) != n - components:
            return False
        for edge in raw:
            if len(edge) != 3:
                return False
            u, v, w = edge
            if isinstance(u, (bool, np.bool_)) or isinstance(v, (bool, np.bool_)) or not isinstance(u, (int, np.integer)) or not isinstance(v, (int, np.integer)):
                return False
            key = (min(u, v), max(u, v))
            if key not in available or not np.isfinite(float(w)) or abs(float(w) - available[key]) > 1e-8 or not union(u, v):
                return False
            total += float(w)
        return abs(total - best) <= 1e-7 * max(1.0, abs(best))
    except Exception:
        return False
