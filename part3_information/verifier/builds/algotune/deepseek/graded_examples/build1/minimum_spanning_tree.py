"""Validator for the minimum spanning tree task."""
import numpy as np
import networkx as nx


class _DSU:
    def __init__(self, n):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            self.parent[ra] = rb
        elif self.rank[ra] > self.rank[rb]:
            self.parent[rb] = ra
        else:
            self.parent[rb] = ra
            self.rank[ra] += 1
        return True


def is_solution(problem, solution) -> bool:
    try:
        num_nodes = int(problem["num_nodes"])
        edges = problem["edges"]
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        mst = solution["mst_edges"]
        # The task format is an ordinary list; a raw ndarray is not accepted.
        if isinstance(mst, np.ndarray) or not isinstance(mst, (list, tuple)):
            return False

        weight_map = {}
        graph = nx.Graph()
        graph.add_nodes_from(range(num_nodes))
        for edge in edges:
            if len(edge) != 3:
                return False
            u, v, w = int(edge[0]), int(edge[1]), float(edge[2])
            if u == v or u < 0 or v < 0 or u >= num_nodes or v >= num_nodes:
                return False
            key = (min(u, v), max(u, v))
            weight_map[key] = w
            graph.add_edge(key[0], key[1], weight=w)

        parsed = []
        seen = set()
        dsu = _DSU(num_nodes)
        total = 0.0
        for edge in mst:
            if len(edge) != 3:
                return False
            u, v, w = int(edge[0]), int(edge[1]), float(edge[2])
            if u == v or u < 0 or v < 0 or u >= num_nodes or v >= num_nodes:
                return False
            key = (min(u, v), max(u, v))
            if key not in weight_map or key in seen:
                return False
            if abs(w - weight_map[key]) > 1e-9 * max(1.0, abs(weight_map[key])):
                return False
            seen.add(key)
            if not dsu.union(u, v):
                return False
            total += weight_map[key]
            parsed.append(key)

        # Compare against a minimum spanning forest (handles disconnected inputs).
        ref_total = 0.0
        ref_count = 0
        for u, v, data in nx.minimum_spanning_edges(graph, data=True):
            ref_total += float(data["weight"])
            ref_count += 1
        if len(parsed) != ref_count:
            return False
        if abs(total - ref_total) > 1e-7 * max(1.0, abs(ref_total)):
            return False

        # The selected edges must connect exactly the same components as the graph.
        graph_components = nx.number_connected_components(graph)
        selected_components = len({dsu.find(i) for i in range(num_nodes)})
        if graph_components != selected_components:
            return False
        return True
    except Exception:
        return False
