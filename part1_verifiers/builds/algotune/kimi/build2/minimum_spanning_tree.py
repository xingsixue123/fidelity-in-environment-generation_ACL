import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem["num_nodes"])
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        for edge in problem["edges"]:
            if len(edge) != 3:
                return False
            u, v, weight = int(edge[0]), int(edge[1]), float(edge[2])
            graph.add_edge(u, v, weight=weight)
        raw_edges = solution["mst_edges"]
        if not isinstance(raw_edges, (list, tuple, np.ndarray)):
            return False
        selected = nx.Graph()
        selected.add_nodes_from(range(n))
        previous = None
        total_weight = 0.0
        for edge in raw_edges:
            if len(edge) != 3:
                return False
            if isinstance(edge[0], (bool, np.bool_)) or isinstance(edge[1], (bool, np.bool_)):
                return False
            u, v = int(edge[0]), int(edge[1])
            if float(edge[0]) != u or float(edge[1]) != v or not 0 <= u < v < n:
                return False
            if previous is not None and (u, v) < previous:
                return False
            previous = (u, v)
            if not graph.has_edge(u, v) or selected.has_edge(u, v):
                return False
            weight = float(edge[2])
            expected_weight = float(graph[u][v]["weight"])
            if not np.isfinite(weight) or not np.isclose(weight, expected_weight, rtol=1e-8, atol=1e-9):
                return False
            selected.add_edge(u, v)
            total_weight += expected_weight
        if not nx.is_forest(selected):
            return False
        original_components = [set(component) for component in nx.connected_components(graph)]
        selected_components = [set(component) for component in nx.connected_components(selected)]
        if sorted(map(sorted, original_components)) != sorted(map(sorted, selected_components)):
            return False
        reference_weight = sum(
            data["weight"] for _, _, data in nx.minimum_spanning_edges(graph, data=True)
        )
        return total_weight <= reference_weight + 1e-8 * max(1.0, abs(reference_weight))
    except BaseException:
        return False
