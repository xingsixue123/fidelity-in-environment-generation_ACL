import numpy as np
import networkx as nx


def _reference_mst(problem):
    G = nx.Graph()
    num_nodes = int(problem['num_nodes'])
    G.add_nodes_from(range(num_nodes))
    for edge in problem['edges']:
        u, v, w = edge
        G.add_edge(u, v, weight=w)
    data = list(nx.minimum_spanning_edges(G, data=True))
    out = []
    for u, v, d in data:
        if u > v:
            u, v = v, u
        out.append([u, v, d['weight']])
    out.sort(key=lambda x: (x[0], x[1]))
    return out


def _as_node(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    try:
        f = float(value)
    except Exception:
        return None
    if not float(f).is_integer():
        return None
    return int(f)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or 'mst_edges' not in solution:
            return False
        try:
            ref = _reference_mst(problem)
        except Exception:
            return False
        edges = solution['mst_edges']
        if not isinstance(edges, (list, tuple, np.ndarray)) or len(edges) != len(ref):
            return False
        for got, want in zip(edges, ref):
            if not isinstance(got, (list, tuple, np.ndarray)) or len(got) != 3:
                return False
            u = _as_node(got[0])
            v = _as_node(got[1])
            if u is None or v is None:
                return False
            if u != want[0] or v != want[1]:
                return False
            try:
                w = float(got[2])
            except Exception:
                return False
            if w != float(want[2]):
                return False
        return True
    except Exception:
        return False
