import networkx as nx


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or "mst_edges" not in solution:
            return False
        graph = nx.Graph()
        graph.add_nodes_from(range(problem["num_nodes"]))
        for edge in problem["edges"]:
            graph.add_edge(edge[0], edge[1], weight=edge[2])
        reference = []
        for u, v, data in nx.minimum_spanning_edges(graph, data=True):
            if u > v:
                u, v = v, u
            reference.append([u, v, data["weight"]])
        reference.sort(key=lambda edge: (edge[0], edge[1]))
        answer = solution["mst_edges"]
        if not isinstance(answer, list) or len(answer) != len(reference):
            return False
        normalized = []
        for edge in answer:
            if not isinstance(edge, (list, tuple)) or len(edge) != 3:
                return False
            u, v, weight = edge
            if isinstance(u, float) and u.is_integer():
                u = int(u)
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            if not isinstance(u, int) or not isinstance(v, int) or u >= v:
                return False
            normalized.append([u, v, float(weight)])
        normalized.sort(key=lambda edge: (edge[0], edge[1]))
        for answered, expected in zip(normalized, reference):
            if answered[:2] != expected[:2] or abs(answered[2] - expected[2]) > 1e-8:
                return False
        return normalized == sorted(normalized, key=lambda edge: (edge[0], edge[1]))
    except Exception:
        return False
