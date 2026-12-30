import networkx as nx


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        G = nx.Graph()
        G.add_nodes_from(range(problem["num_nodes"]))
        for u, v, weight in problem["edges"]:
            G.add_edge(u, v, weight=weight)
        reference = []
        for u, v, data in nx.minimum_spanning_edges(G, data=True):
            if u > v:
                u, v = v, u
            reference.append([u, v, data["weight"]])
        reference.sort(key=lambda edge: (edge[0], edge[1]))
        answer = solution.get("mst_edges")
        if not isinstance(answer, list) or len(answer) != len(reference):
            return False
        for result, expected in zip(answer, reference):
            if not isinstance(result, list) or len(result) != 3:
                return False
            if (result[0], result[1]) != (expected[0], expected[1]) or abs(float(result[2]) - float(expected[2])) > 1e-6:
                return False
        return True
    except Exception:
        return False
