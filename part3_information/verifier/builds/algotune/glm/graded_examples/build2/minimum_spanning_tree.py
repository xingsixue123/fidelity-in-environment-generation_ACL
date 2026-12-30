import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        n_nodes = int(problem["num_nodes"])
        edges = problem["edges"]
        answer = solution["mst_edges"]
        answer_array = np.asarray(answer)
        if answer_array.ndim != 2 or answer_array.shape != (n_nodes - 1, 3):
            return False
        edge_weights = {}
        for edge in edges:
            u, v, weight = int(edge[0]), int(edge[1]), float(edge[2])
            if u > v:
                u, v = v, u
            edge_weights[(u, v)] = weight
        selected = []
        previous = None
        total_weight = 0.0
        for edge in answer_array:
            u, v = int(edge[0]), int(edge[1])
            weight = float(edge[2])
            if u > v:
                return False
            if previous is not None and (u, v) <= previous:
                return False
            if (u, v) not in edge_weights or abs(weight - edge_weights[(u, v)]) > 1e-7:
                return False
            previous = (u, v)
            selected.append((u, v))
            total_weight += weight

        parent = list(range(n_nodes))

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
        if len({find(node) for node in range(n_nodes)}) != 1:
            return False

        sorted_edges = sorted(((float(weight), u, v) for (u, v), weight in edge_weights.items()))
        parent = list(range(n_nodes))
        components = n_nodes
        optimal_weight = 0.0
        for weight, u, v in sorted_edges:
            ru, rv = find(u), find(v)
            if ru != rv:
                parent[ru] = rv
                components -= 1
                optimal_weight += weight
        if components != 1:
            return False
        return total_weight <= optimal_weight + 1e-6 * (1.0 + abs(optimal_weight))
    except Exception:
        return False
