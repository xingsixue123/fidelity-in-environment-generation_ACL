import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        count = int(problem["num_nodes"])
        supplied = solution["mst_edges"]
        if not isinstance(supplied, list):
            return False
        graph = nx.Graph()
        graph.add_nodes_from(range(count))
        for edge in problem["edges"]:
            graph.add_edge(int(edge[0]), int(edge[1]), weight=float(edge[2]))
        candidate = nx.Graph()
        candidate.add_nodes_from(range(count))
        previous = None
        total = 0.0
        for edge in supplied:
            if not isinstance(edge, (list, tuple)) or len(edge) != 3:
                return False
            first, second, weight = edge
            if isinstance(first, (bool, np.bool_)) or isinstance(second, (bool, np.bool_)):
                return False
            if not isinstance(first, (int, np.integer)) or not isinstance(second, (int, np.integer)):
                return False
            first, second = int(first), int(second)
            weight = float(weight)
            if first >= second or not graph.has_edge(first, second) or not np.isfinite(weight):
                return False
            expected_weight = float(graph[first][second]["weight"])
            if not np.isclose(weight, expected_weight, rtol=1e-7, atol=1e-8):
                return False
            key = (first, second)
            if previous is not None and key <= previous:
                return False
            previous = key
            if candidate.has_edge(first, second):
                return False
            candidate.add_edge(first, second, weight=weight)
            total += weight
        if not nx.is_forest(candidate):
            return False
        reference = nx.minimum_spanning_tree(graph)
        if candidate.number_of_edges() != reference.number_of_edges():
            return False
        for component in nx.connected_components(graph):
            if not nx.is_connected(candidate.subgraph(component)):
                return False
        reference_weight = sum(float(data["weight"]) for _, _, data in reference.edges(data=True))
        return bool(np.isclose(total, reference_weight, rtol=1e-7, atol=1e-7))
    except BaseException:
        return False
