import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        n = int(problem["num_nodes"])
        edges = problem["edges"]
        if n < 1:
            return False
        edge_map = {}
        for edge in edges:
            u, v, weight = int(edge[0]), int(edge[1]), float(edge[2])
            if not (0 <= u < n and 0 <= v < n) or u == v:
                return False
            edge_map.setdefault((min(u, v), max(u, v)), []).append(weight)
        output = solution.get("mst_edges")
        if not isinstance(output, (list, tuple)) or len(output) != n - 1:
            return False
        normalized = []
        keys = []
        previous = None
        for edge in output:
            u, v, weight = int(edge[0]), int(edge[1]), float(edge[2])
            key = (min(u, v), max(u, v))
            if key not in edge_map or not any(abs(weight - candidate) <= 1e-8 * max(1.0, abs(candidate)) for candidate in edge_map[key]):
                return False
            if key[0] != u:
                return False
            if previous is not None and key <= previous:
                return False
            previous = key
            keys.append(key)
            normalized.append((u, v, weight))
        if len(set(keys)) != len(keys):
            return False
        parent = list(range(n))

        def find(node):
            while parent[node] != node:
                parent[node] = parent[parent[node]]
                node = parent[node]
            return node

        for u, v, _ in normalized:
            root_u, root_v = find(u), find(v)
            if root_u == root_v:
                return False
            parent[root_u] = root_v
        if len({find(i) for i in range(n)}) != 1:
            return False
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        graph.add_weighted_edges_from((u, v, w) for u, v, w in edges)
        reference = nx.minimum_spanning_tree(graph, weight="weight")
        reference_weight = sum(float(data["weight"]) for _, _, data in reference.edges(data=True))
        solution_weight = sum(weight for _, _, weight in normalized)
        return solution_weight <= reference_weight + 1e-7 * max(1.0, abs(reference_weight))
    except Exception:
        return False
