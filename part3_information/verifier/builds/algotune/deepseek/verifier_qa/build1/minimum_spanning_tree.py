import numpy as np
import networkx as nx


def _node_value(value):
    if isinstance(value, (bool, np.bool_)):
        return None
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        v = float(value)
        if np.isfinite(v) and abs(v - round(v)) <= 1e-9:
            return int(round(v))
    return None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or "mst_edges" not in (solution if isinstance(solution, dict) else {}):
            return False
        num_nodes = int(problem["num_nodes"])
        input_edges = problem["edges"]
        if num_nodes < 0:
            return False

        g = nx.Graph()
        g.add_nodes_from(range(num_nodes))
        for edge in input_edges:
            u, v, w = edge[0], edge[1], edge[2]
            g.add_edge(int(u), int(v), weight=float(w))
        reference = []
        for u, v, data in nx.minimum_spanning_edges(g, data=True):
            if u > v:
                u, v = v, u
            reference.append([int(u), int(v), float(data["weight"])])
        reference.sort(key=lambda e: (e[0], e[1]))

        raw = solution["mst_edges"]
        if not isinstance(raw, (list, tuple, np.ndarray)):
            return False
        edges = []
        for row in raw:
            if not isinstance(row, (list, tuple, np.ndarray)) or len(row) != 3:
                return False
            u = _node_value(row[0])
            v = _node_value(row[1])
            if u is None or v is None or u >= v:
                return False
            try:
                w = float(row[2])
            except Exception:
                return False
            if not np.isfinite(w):
                return False
            edges.append([u, v, w])
        if len(edges) != len(reference):
            return False
        if edges != sorted(edges, key=lambda e: (e[0], e[1])):
            return False
        for got, want in zip(edges, reference):
            if got[0] != want[0] or got[1] != want[1] or got[2] != want[2]:
                return False
        return True
    except Exception:
        return False
