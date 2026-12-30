import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        n = int(problem['num_nodes'])
        edges = problem['edges']
        if not isinstance(solution, dict) or 'mst_edges' not in solution:
            return False
        out = solution['mst_edges']
        if not isinstance(out, (list, tuple, np.ndarray)):
            return False

        # Multiset of graph edges (undirected).
        available = {}
        G = nx.Graph()
        G.add_nodes_from(range(n))
        for e in edges:
            if len(e) < 3:
                return False
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if not (0 <= u < n and 0 <= v < n) or u == v:
                return False
            key = (min(u, v), max(u, v))
            available.setdefault(key, []).append(w)
            if not G.has_edge(u, v) or w < G[u][v]['weight']:
                G.add_edge(u, v, weight=w)

        ref_edges = list(nx.minimum_spanning_edges(G, data=True))
        ref_total = float(sum(float(data['weight']) for _, _, data in ref_edges))
        if len(out) != len(ref_edges):
            return False

        used_keys = []
        total = 0.0
        rem = {k: list(v) for k, v in available.items()}
        for e in out:
            if len(e) < 3:
                return False
            u, v, w = int(e[0]), int(e[1]), float(e[2])
            if not (0 <= u < n and 0 <= v < n) or u == v:
                return False
            key = (min(u, v), max(u, v))
            if key not in rem or not rem[key]:
                return False
            if not any(np.isclose(w, x, rtol=0.0, atol=1e-9) for x in rem[key]):
                return False
            # consume one matching edge
            pos = min(range(len(rem[key])), key=lambda z: abs(rem[key][z] - w))
            rem[key].pop(pos)
            used_keys.append(key)
            total += w

        if len(set(used_keys)) != len(used_keys):
            return False
        T = nx.Graph()
        T.add_nodes_from(range(n))
        T.add_edges_from(used_keys)
        if nx.number_connected_components(T) != nx.number_connected_components(G):
            return False
        if nx.number_of_edges(T) != n - nx.number_connected_components(G):
            return False
        return total <= ref_total + 1e-6 * (1.0 + abs(ref_total))
    except Exception:
        return False
