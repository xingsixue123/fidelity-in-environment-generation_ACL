import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        num_nodes = int(problem["num_nodes"])
        edges = problem["edges"]
        if num_nodes < 0:
            return False
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        graph = nx.Graph()
        graph.add_nodes_from(range(num_nodes))
        weight_map = {}
        for edge in edges:
            if len(edge) != 3:
                return False
            u, v, w = int(edge[0]), int(edge[1]), float(edge[2])
            if u < 0 or u >= num_nodes or v < 0 or v >= num_nodes or u == v:
                return False
            if not np.isfinite(w):
                return False
            graph.add_edge(u, v, weight=w)
            weight_map[(min(u, v), max(u, v))] = w
        components = nx.number_connected_components(graph)
        expected_edges = num_nodes - components
        reference = nx.minimum_spanning_tree(graph)
        reference_total = float(sum(data["weight"] for _, _, data in reference.edges(data=True)))
        sol_edges = np.asarray(solution["mst_edges"], dtype=float)
        if expected_edges == 0:
            return sol_edges.size == 0 and abs(reference_total) <= 1e-9
        if sol_edges.ndim != 2 or sol_edges.shape != (expected_edges, 3):
            return False
        if not np.all(np.isfinite(sol_edges)):
            return False
        parent = list(range(num_nodes))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        pairs = []
        total = 0.0
        for edge in sol_edges:
            if (abs(edge[0] - round(edge[0])) > 1e-9
                    or abs(edge[1] - round(edge[1])) > 1e-9):
                return False
            u, v, w = int(round(edge[0])), int(round(edge[1])), float(edge[2])
            if u < 0 or u >= num_nodes or v < 0 or v >= num_nodes or u == v:
                return False
            key = (min(u, v), max(u, v))
            if key not in weight_map:
                return False
            if not np.isfinite(w) or abs(w - weight_map[key]) > 1e-6 * max(1.0, abs(weight_map[key])):
                return False
            ru, rv = find(u), find(v)
            if ru == rv:
                return False
            parent[ru] = rv
            pairs.append((u, v))
            total += w
        if pairs != sorted(pairs):
            return False
        return abs(total - reference_total) <= 1e-6 * max(1.0, abs(reference_total)) + 1e-9
    except Exception:
        return False
