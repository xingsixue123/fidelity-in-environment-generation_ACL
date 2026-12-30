import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        count = int(problem["num_nodes"])
        graph = nx.Graph()
        graph.add_nodes_from(range(count))
        edge_weights = {}
        for raw_u, raw_v, raw_weight in problem["edges"]:
            u, v = sorted((int(raw_u), int(raw_v)))
            weight = float(raw_weight)
            graph.add_edge(u, v, weight=weight)
            edge_weights[(u, v)] = weight
        reference_edges = list(nx.minimum_spanning_edges(graph, data=True))
        reference_weight = sum(float(data["weight"]) for _, _, data in reference_edges)
        raw_edges = solution["mst_edges"]
        if not isinstance(raw_edges, (list, tuple, np.ndarray)):
            return False
        parent = list(range(count))

        def root(node):
            while parent[node] != node:
                parent[node] = parent[parent[node]]
                node = parent[node]
            return node

        previous = (-1, -1)
        seen = set()
        total = 0.0
        selected = 0
        for edge in raw_edges:
            if not isinstance(edge, (list, tuple, np.ndarray)) or len(edge) != 3:
                return False
            raw_u, raw_v, raw_weight = edge
            if any(isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) for value in (raw_u, raw_v)):
                return False
            u, v = int(raw_u), int(raw_v)
            if u > v:
                u, v = v, u
            if u < 0 or v >= count or u == v or (u, v) not in edge_weights or (u, v) in seen:
                return False
            if (u, v) < previous:
                return False
            previous = (u, v)
            seen.add((u, v))
            if isinstance(raw_weight, (bool, np.bool_, complex, np.complexfloating, str, bytes)):
                return False
            weight = float(raw_weight)
            if not np.isfinite(weight) or not np.isclose(weight, edge_weights[(u, v)], rtol=1e-9, atol=1e-9):
                return False
            root_u, root_v = root(u), root(v)
            if root_u == root_v:
                return False
            parent[root_u] = root_v
            total += weight
            selected += 1
        if selected != len(reference_edges):
            return False
        if len({root(node) for node in range(count)}) != nx.number_connected_components(graph):
            return False
        return bool(np.isclose(total, reference_weight, rtol=1e-8, atol=1e-8))
    except Exception:
        return False
