import numpy as np
import networkx as nx
from numbers import Real, Integral


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem['num_nodes'])
        edges = solution['mst_edges']
        if not isinstance(edges, (list, tuple, np.ndarray)):
            return False
        G = nx.Graph()
        G.add_nodes_from(range(n))
        for u, v, w in problem['edges']:
            G.add_edge(int(u), int(v), weight=float(w))
        H = nx.Graph()
        H.add_nodes_from(range(n))
        weight = 0.0
        seen = set()
        for edge in edges:
            if len(edge) != 3:
                return False
            u, v, w = edge
            if not isinstance(u, Integral) or not isinstance(v, Integral) or isinstance(u, bool) or isinstance(v, bool) or not isinstance(w, Real) or isinstance(w, bool):
                return False
            u, v = int(u), int(v)
            if not 0 <= u < n or not 0 <= v < n or u == v or not G.has_edge(u, v):
                return False
            pair = tuple(sorted((u, v)))
            if pair in seen or not np.isfinite(float(w)) or abs(float(w)-G[u][v]['weight']) > 1e-7:
                return False
            seen.add(pair)
            H.add_edge(u, v)
            weight += float(w)
        if not nx.is_forest(H):
            return False
        if {frozenset(c) for c in nx.connected_components(H)} != {frozenset(c) for c in nx.connected_components(G)}:
            return False
        ref = nx.minimum_spanning_tree(G)
        optimum = sum(data['weight'] for _, _, data in ref.edges(data=True))
        return bool(abs(weight-optimum) <= 1e-7 * max(1, abs(optimum)))
    except Exception:
        return False
