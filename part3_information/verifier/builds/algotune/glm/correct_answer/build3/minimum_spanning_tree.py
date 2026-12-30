import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        edges = problem["edges"]
        candidate = solution["mst_edges"]
    except Exception:
        return False

    try:
        if n <= 0 or not isinstance(candidate, (list, tuple, np.ndarray)):
            return False
        edge_weights = {}
        for edge in edges:
            if len(edge) != 3:
                return False
            first, second, weight = float(edge[0]), float(edge[1]), float(edge[2])
            if not (first.is_integer() and second.is_integer()):
                return False
            u, v = int(first), int(second)
            if u < 0 or v < 0 or u >= n or v >= n or u == v or not np.isfinite(weight):
                return False
            key = (min(u, v), max(u, v))
            edge_weights.setdefault(key, []).append(weight)
        if len(candidate) != n - 1:
            return False
        parent = list(range(n))

        def find(node):
            while parent[node] != node:
                parent[node] = parent[parent[node]]
                node = parent[node]
            return node

        total = 0.0
        for edge in candidate:
            if len(edge) != 3:
                return False
            first, second, weight = float(edge[0]), float(edge[1]), float(edge[2])
            if not (first.is_integer() and second.is_integer()):
                return False
            u, v = int(first), int(second)
            if u < 0 or v < 0 or u >= n or u == v or not np.isfinite(weight):
                return False
            key = (min(u, v), max(u, v))
            if key not in edge_weights or not any(abs(weight - existing) <= 1e-8 * (1.0 + abs(existing)) for existing in edge_weights[key]):
                return False
            root_u, root_v = find(u), find(v)
            if root_u == root_v:
                return False
            parent[root_u] = root_v
            total += weight
        optimum = 0.0
        parent = list(range(n))
        found = 0
        for u, v, weight in sorted(edges, key=lambda edge: float(edge[2])):
            root_u, root_v = find(int(u)), find(int(v))
            if root_u != root_v:
                parent[root_u] = root_v
                optimum += float(weight)
                found += 1
        if found != n - 1:
            return False
        return abs(total - optimum) <= 1e-7 * (1.0 + abs(optimum))
    except Exception:
        return False
