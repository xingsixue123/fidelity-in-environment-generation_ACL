import numpy as np


def _find(parent, node):
    while parent[node] != node:
        parent[node] = parent[parent[node]]
        node = parent[node]
    return node


def is_solution(problem, solution) -> bool:
    try:
        num_nodes = int(problem["num_nodes"])
        edges = problem["edges"]
        candidate = solution["mst_edges"]
        if len(candidate) != num_nodes - 1:
            return False
        input_edges = {}
        for edge in edges:
            u, v, weight = int(edge[0]), int(edge[1]), float(edge[2])
            if not (0 <= u < num_nodes and 0 <= v < num_nodes and u != v):
                return False
            input_edges[(min(u, v), max(u, v))] = weight
        parent = list(range(num_nodes))
        total = 0.0
        previous = None
        seen = set()
        for edge in candidate:
            u, v = int(edge[0]), int(edge[1])
            weight = float(edge[2])
            key = (min(u, v), max(u, v))
            if key not in input_edges or abs(input_edges[key] - weight) > 1e-7 * (1.0 + abs(weight)) or key in seen:
                return False
            if previous is not None and (u, v) < previous:
                return False
            previous = (u, v)
            seen.add(key)
            root_u, root_v = _find(parent, u), _find(parent, v)
            if root_u == root_v:
                return False
            parent[root_u] = root_v
            total += weight
        ordered = sorted(input_edges.items(), key=lambda item: (item[1], item[0]))
        parent = list(range(num_nodes))
        reference = 0.0
        components = num_nodes
        for (u, v), weight in ordered:
            root_u, root_v = _find(parent, u), _find(parent, v)
            if root_u != root_v:
                parent[root_u] = root_v
                reference += weight
                components -= 1
        return components == 1 and total <= reference + 1e-6 * (1.0 + abs(reference))
    except Exception:
        return False
