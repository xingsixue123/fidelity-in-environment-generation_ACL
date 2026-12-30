import networkx as nx
import numpy as np

from _validator_utils import valid_mapping_keys


def is_solution(problem, solution) -> bool:
    try:
        if not valid_mapping_keys(solution, ("mst_edges",)):
            return False
        n_nodes = int(problem["num_nodes"])
        input_edges = problem["edges"]
        graph = nx.Graph()
        graph.add_nodes_from(range(n_nodes))
        edge_weights = {}
        for u, v, weight in input_edges:
            u, v, weight = int(u), int(v), float(weight)
            if not (0 <= u < n_nodes and 0 <= v < n_nodes and u != v):
                return False
            edge_weights.setdefault((min(u, v), max(u, v)), []).append(weight)
            graph.add_edge(u, v, weight=weight)
        if not nx.is_connected(graph):
            return False
        result = solution["mst_edges"]
        if not isinstance(result, (list, tuple)):
            return False
        normalized = []
        for edge in result:
            if not isinstance(edge, (list, tuple)) or len(edge) != 3:
                return False
            u, v, weight = int(edge[0]), int(edge[1]), float(edge[2])
            if not (0 <= u < n_nodes and 0 <= v < n_nodes and u != v):
                return False
            normalized.append((min(u, v), max(u, v), weight))
        if normalized != sorted(normalized, key=lambda edge: (edge[0], edge[1])):
            return False
        if len(normalized) != n_nodes - 1 or len({(edge[0], edge[1]) for edge in normalized}) != n_nodes - 1:
            return False
        for u, v, weight in normalized:
            if (u, v) not in edge_weights:
                return False
            if not any(np.isclose(weight, candidate, atol=1e-6, rtol=1e-6) for candidate in edge_weights[(u, v)]):
                return False
        total_weight = sum(weight for _, _, weight in normalized)
        reference_weight = nx.minimum_spanning_tree(graph).size(weight="weight")
        return total_weight <= reference_weight + 1e-6 * max(1.0, abs(reference_weight))
    except Exception:
        return False

