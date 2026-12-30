import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem['num_nodes'])
        original = {(min(int(u), int(v)), max(int(u), int(v))): float(w)
                    for u, v, w in problem['edges']}
        chosen = solution['mst_edges']
        if not isinstance(chosen, (list, tuple, np.ndarray)):
            return False
        parent = list(range(n))
        def find(x):
            while parent[x] != x:
                x = parent[x]
            return x
        total = 0.0
        for edge in chosen:
            u, v, w = edge
            if not isinstance(u, (int, float, np.number)) or not isinstance(v, (int, float, np.number)):
                return False
            if not np.isfinite(u) or not np.isfinite(v) or int(u) != u or int(v) != v:
                return False
            u, v = int(u), int(v)
            if not (0 <= u < n and 0 <= v < n) or u == v:
                return False
            key = (min(u, v), max(u, v))
            if key not in original or not np.isfinite(w) or abs(w - original[key]) > 1e-7:
                return False
            ru, rv = find(u), find(v)
            if ru == rv:
                return False
            parent[ru] = rv
            total += w
        count = len(chosen)
        opt_parent = list(range(n))
        def opt_find(x):
            while opt_parent[x] != x:
                x = opt_parent[x]
            return x
        optimal = 0.0
        opt_count = 0
        for (u, v), w in sorted(original.items(), key=lambda e: e[1]):
            ru, rv = opt_find(u), opt_find(v)
            if ru != rv:
                opt_parent[ru] = rv
                optimal += w
                opt_count += 1
        return bool(count == opt_count and abs(total - optimal) <= 1e-6 * max(1, abs(optimal)))
    except BaseException:
        return False
