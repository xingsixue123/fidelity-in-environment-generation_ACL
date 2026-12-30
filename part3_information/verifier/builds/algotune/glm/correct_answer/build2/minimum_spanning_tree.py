import numpy as np


def is_solution(problem, solution):
    try:
        num_nodes = int(problem["num_nodes"])
        edges = problem["edges"]
        if not isinstance(edges, list) or num_nodes <= 0:
            return False
        if len(edges) < num_nodes - 1:
            return False
        for edge in edges:
            u, v, weight = edge
            if int(u) < 0 or int(u) >= num_nodes or int(v) < 0 or int(v) >= num_nodes:
                return False
            if not np.isfinite(float(weight)) or float(weight) < 0:
                return False

        mst_edges = solution["mst_edges"]
        if not isinstance(mst_edges, list) or len(mst_edges) != num_nodes - 1:
            return False
        for edge in mst_edges:
            if not isinstance(edge, list) or len(edge) != 3:
                return False

        parent = list(range(num_nodes))

        def find(node):
            while parent[node] != node:
                parent[node] = parent[parent[node]]
                node = parent[node]
            return node

        def union(node_a, node_b):
            root_a, root_b = find(node_a), find(node_b)
            if root_a == root_b:
                return False
            parent[root_a] = root_b
            return True

        total_weight = 0.0
        edge_options = {}
        for edge in edges:
            key = tuple(sorted((int(edge[0]), int(edge[1]))))
            edge_options.setdefault(key, []).append(float(edge[2]))
        for edge in mst_edges:
            u, v, weight = edge
            u, v = int(u), int(v)
            if u < 0 or u >= num_nodes or v < 0 or v >= num_nodes:
                return False
            weight = float(weight)
            if not np.isfinite(weight):
                return False
            if u > v:
                u, v = v, u
            if not any(np.isclose(candidate, weight, atol=1e-12, rtol=1e-12)
                       for candidate in edge_options.get((u, v), [])):
                return False
            total_weight += weight
            if not union(u, v):
                return False
        roots = {find(i) for i in range(num_nodes)}
        sorted_edges = sorted(edges, key=lambda edge: float(edge[2]))
        kruskal_weight = 0.0
        parent = list(range(num_nodes))
        kruskal_edges = 0
        for edge in sorted_edges:
            if union(int(edge[0]), int(edge[1])):
                kruskal_weight += float(edge[2])
                kruskal_edges += 1
                if kruskal_edges == num_nodes - 1:
                    break
        return kruskal_edges == num_nodes - 1 and np.isclose(total_weight, kruskal_weight)
    except Exception:
        return False

