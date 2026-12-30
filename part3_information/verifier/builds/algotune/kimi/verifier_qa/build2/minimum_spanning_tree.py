import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or type(solution.get("mst_edges")) is not list:
            return False
        submitted = solution["mst_edges"]
        if any(type(edge) is not list or len(edge) != 3 for edge in submitted):
            return False
        graph = nx.Graph()
        graph.add_nodes_from(range(problem["num_nodes"]))
        for u, v, weight in problem["edges"]:
            graph.add_edge(u, v, weight=weight)
        reference = []
        for u, v, data in nx.minimum_spanning_edges(graph, data=True):
            if u > v:
                u, v = v, u
            reference.append([u, v, data["weight"]])
        reference.sort(key=lambda edge: (edge[0], edge[1]))
        return submitted == reference
    except Exception:
        return False
