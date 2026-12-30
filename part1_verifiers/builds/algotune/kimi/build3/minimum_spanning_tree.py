import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        count = int(problem["num_nodes"])
        graph = nx.Graph()
        graph.add_nodes_from(range(count))
        weights = {}
        for edge in problem["edges"]:
            u, v, weight = int(edge[0]), int(edge[1]), float(edge[2])
            key = (min(u, v), max(u, v))
            graph.add_edge(u, v, weight=weight)
            weights[key] = weight
        raw_edges = solution["mst_edges"]
        if not isinstance(raw_edges, (list, tuple, np.ndarray)):
            return False
        normalized = []
        for edge in raw_edges:
            if len(edge) != 3:
                return False
            u, v = int(edge[0]), int(edge[1])
            if isinstance(edge[0], (bool, np.bool_)) or isinstance(edge[1], (bool, np.bool_)) or float(edge[0]) != u or float(edge[1]) != v:
                return False
            key = (min(u, v), max(u, v))
            if u == v or key not in weights:
                return False
            weight = float(edge[2])
            if not np.isfinite(weight) or not np.isclose(weight, weights[key], rtol=1e-9, atol=1e-9):
                return False
            normalized.append([key[0], key[1], weights[key]])
        if normalized != sorted(normalized, key=lambda edge: (edge[0], edge[1])):
            return False
        keys = [(edge[0], edge[1]) for edge in normalized]
        if len(set(keys)) != len(keys):
            return False
        parent = list(range(count))

        def find(node):
            while parent[node] != node:
                parent[node] = parent[parent[node]]
                node = parent[node]
            return node

        for u, v, _ in normalized:
            root_u, root_v = find(u), find(v)
            if root_u == root_v:
                return False
            parent[root_u] = root_v
        component_count = nx.number_connected_components(graph)
        if len(normalized) != count - component_count:
            return False
        reference_weight = sum(data["weight"] for _, _, data in nx.minimum_spanning_edges(graph, data=True))
        candidate_weight = sum(edge[2] for edge in normalized)
        return bool(np.isclose(candidate_weight, reference_weight, rtol=1e-8, atol=1e-8))
    except Exception:
        return False
