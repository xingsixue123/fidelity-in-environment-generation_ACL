import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        num_nodes = int(problem["num_nodes"])
        raw_edges = problem["edges"]
        weights = {}
        G = nx.Graph()
        G.add_nodes_from(range(num_nodes))
        for edge in raw_edges:
            if len(edge) != 3:
                return False
            u, v, w = int(edge[0]), int(edge[1]), float(edge[2])
            if u == v or not (0 <= u < num_nodes and 0 <= v < num_nodes) or not np.isfinite(w):
                continue
            key = (min(u, v), max(u, v))
            if key not in weights or w < weights[key]:
                weights[key] = w
            G.add_edge(u, v, weight=w)
        if not isinstance(solution, dict):
            return False
        components = nx.number_connected_components(G) if num_nodes > 0 else 0
        edges = solution["mst_edges"]
        expected_count = max(0, num_nodes - components)
        if not isinstance(edges, (list, tuple)) or len(edges) != expected_count:
            return False

        parent = list(range(num_nodes))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        total = 0.0
        seen = set()
        for edge in edges:
            if len(edge) != 3:
                return False
            uv = float(edge[0])
            vv = float(edge[1])
            if uv != int(uv) or vv != int(vv):
                return False
            u, v, w = int(uv), int(vv), float(edge[2])
            if u == v or not (0 <= u < num_nodes and 0 <= v < num_nodes) or not np.isfinite(w):
                return False
            key = (min(u, v), max(u, v))
            if key in seen or key not in weights:
                return False
            seen.add(key)
            if abs(weights[key] - w) > 1e-7 * max(1.0, abs(weights[key]), abs(w)):
                return False
            ru, rv = find(u), find(v)
            if ru == rv:
                return False
            parent[ru] = rv
            total += w

        if num_nodes > 0 and len({find(i) for i in range(num_nodes)}) != components:
            return False
        tree = nx.minimum_spanning_tree(G, weight="weight")
        optimum = float(sum(d["weight"] for _, _, d in tree.edges(data=True)))
        return abs(total - optimum) <= 1e-7 * max(1.0, abs(optimum), abs(total))
    except Exception:
        return False
