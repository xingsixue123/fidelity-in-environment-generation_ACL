import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        edges = solution["mst_edges"]
        if not isinstance(edges, (list, tuple)) or len(edges) > max(0, n - 1):
            return False
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        edge_weights = {}
        for u, v, weight in problem["edges"]:
            graph.add_edge(int(u), int(v), weight=float(weight))
            edge_weights[tuple(sorted((int(u), int(v))))] = float(weight)
        selected = nx.Graph()
        selected.add_nodes_from(range(n))
        used = set()
        total = 0.0
        for edge in edges:
            if not isinstance(edge, (list, tuple, np.ndarray)) or len(edge) != 3:
                return False
            u, v = int(edge[0]), int(edge[1])
            if edge[0] != u or edge[1] != v:
                return False
            key = tuple(sorted((u, v)))
            if key not in edge_weights or key in used or u == v:
                return False
            if not np.isclose(float(edge[2]), edge_weights[key], rtol=1e-8, atol=1e-9):
                return False
            used.add(key)
            selected.add_edge(u, v)
            total += edge_weights[key]
        if not nx.is_forest(selected):
            return False
        original_components = list(nx.connected_components(graph))
        if len(edges) != n - len(original_components):
            return False
        for component in original_components:
            subgraph = selected.subgraph(component)
            if not nx.is_connected(subgraph):
                return False
        reference = nx.minimum_spanning_edges(graph, data=True)
        best = sum(data["weight"] for _, _, data in reference)
        return bool(np.isclose(total, best, rtol=1e-7, atol=1e-8))
    except Exception:
        return False
