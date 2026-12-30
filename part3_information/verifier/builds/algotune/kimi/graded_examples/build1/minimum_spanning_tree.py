import numbers
import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        submitted = solution["mst_edges"]
        if not isinstance(submitted, list) or any(not isinstance(edge, list) for edge in submitted):
            return False
        node_count = int(problem["num_nodes"])
        graph = nx.Graph()
        graph.add_nodes_from(range(node_count))
        weights = {}
        for edge in problem["edges"]:
            u, v, w = int(edge[0]), int(edge[1]), float(edge[2])
            graph.add_edge(u, v, weight=w)
            weights[(min(u, v), max(u, v))] = w
        reference_weight = float(sum(data["weight"] for _, _, data in nx.minimum_spanning_edges(graph, data=True)))
        parent = list(range(node_count))
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        used = set()
        total = 0.0
        normalized = []
        for edge in submitted:
            if len(edge) != 3:
                return False
            u_raw, v_raw, w_raw = edge
            if isinstance(u_raw, (bool, np.bool_)) or isinstance(v_raw, (bool, np.bool_)) or not isinstance(u_raw, numbers.Integral) or not isinstance(v_raw, numbers.Integral):
                return False
            u, v, w = int(u_raw), int(v_raw), float(w_raw)
            key = (min(u, v), max(u, v))
            if key not in weights or key in used or u == v or not np.isclose(w, weights[key], rtol=0.0, atol=1e-8):
                return False
            used.add(key)
            normalized.append(key)
            total += w
            ru, rv = find(u), find(v)
            if ru == rv:
                return False
            parent[ru] = rv
        if normalized != sorted(normalized):
            return False
        component_count = nx.number_connected_components(graph)
        if len(used) != node_count - component_count:
            return False
        roots = {find(node) for node in range(node_count)}
        if len(roots) != component_count:
            return False
        return bool(np.isclose(total, reference_weight, rtol=1e-6, atol=1e-8))
    except Exception:
        return False
