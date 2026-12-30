import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        edges = problem["edges"]
        submitted = np.asarray(solution["mst_edges"], dtype=float)
        if submitted.ndim != 2 or submitted.shape[1] != 3 or submitted.shape[0] != n - 1:
            return False
        lookup = {}
        for u, v, w in edges:
            u, v, w = int(u), int(v), float(w)
            if not (0 <= u < n and 0 <= v < n) or u == v:
                return False
            key = (min(u, v), max(u, v))
            if key in lookup:
                return False
            lookup[key] = w
        normalized = np.asarray([[min(int(u), int(v)), max(int(u), int(v)), float(w)] for u, v, w in submitted])
        if np.any(normalized[:, :2] < 0) or np.any(normalized[:, :2] >= n) or np.any(normalized[:, 0] >= normalized[:, 1]):
            return False
        selected = {(int(u), int(v)): float(w) for u, v, w in normalized}
        if any(key not in lookup or abs(lookup[key] - value) > 1e-7 * max(1, abs(value)) for key, value in selected.items()):
            return False
        parent = list(range(n))

        def find(node):
            while parent[node] != node:
                parent[node] = parent[parent[node]]
                node = parent[node]
            return node

        for u, v in selected:
            ru, rv = find(u), find(v)
            if ru == rv:
                return False
            parent[ru] = rv
        parent = list(range(n))
        minimum_cost = 0.0
        for (u, v), w in sorted(lookup.items(), key=lambda item: item[1]):
            ru, rv = find(u), find(v)
            if ru != rv:
                parent[ru] = rv
                minimum_cost += w
        components = len({find(i) for i in range(n)})
        return components == 1 and abs(sum(selected.values()) - minimum_cost) <= 1e-6 * max(1, abs(minimum_cost))
    except Exception:
        return False
