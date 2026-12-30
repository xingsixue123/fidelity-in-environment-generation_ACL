import numbers
import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        node_count = int(problem["num_nodes"])
        graph = nx.Graph()
        graph.add_nodes_from(range(node_count))
        edge_weights = {}
        for edge in problem["edges"]:
            if len(edge) != 3:
                return False
            start, end, weight = edge
            start, end = int(start), int(end)
            graph.add_edge(start, end, weight=float(weight))
            edge_weights[min(start, end), max(start, end)] = float(weight)
        raw_edges = solution["mst_edges"]
        chosen = nx.Graph()
        chosen.add_nodes_from(range(node_count))
        normalized = []
        total_weight = 0.0
        for edge in raw_edges:
            if len(edge) != 3:
                return False
            start, end, weight = edge
            if isinstance(start, (bool, np.bool_)) or isinstance(end, (bool, np.bool_)):
                return False
            if not isinstance(start, numbers.Integral) or not isinstance(end, numbers.Integral):
                return False
            start, end, weight = int(start), int(end), float(weight)
            key = min(start, end), max(start, end)
            if start == end or key not in edge_weights or not np.isfinite(weight):
                return False
            if not np.isclose(weight, edge_weights[key], rtol=1e-9, atol=1e-9):
                return False
            if chosen.has_edge(start, end) or nx.has_path(chosen, start, end):
                return False
            chosen.add_edge(start, end)
            normalized.append(key)
            total_weight += weight
        if normalized != sorted(normalized):
            return False
        expected = list(nx.minimum_spanning_edges(graph, data=True))
        if len(raw_edges) != len(expected):
            return False
        optimal_weight = sum(float(data["weight"]) for _, _, data in expected)
        return bool(np.isclose(total_weight, optimal_weight, rtol=1e-8, atol=1e-8))
    except Exception:
        return False
