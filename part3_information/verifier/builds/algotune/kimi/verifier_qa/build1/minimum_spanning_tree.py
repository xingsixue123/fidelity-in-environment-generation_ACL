from numbers import Real

import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if type(solution) is not dict or type(solution.get("mst_edges")) is not list:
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
        answer = solution["mst_edges"]
        if len(answer) != len(reference):
            return False
        for actual, expected in zip(answer, reference):
            if type(actual) is not list or len(actual) != 3:
                return False
            if not all(isinstance(value, Real) and np.isfinite(value) for value in actual):
                return False
            if actual[0] != int(actual[0]) or actual[1] != int(actual[1]):
                return False
            if int(actual[0]) >= int(actual[1]):
                return False
            if int(actual[0]) != expected[0] or int(actual[1]) != expected[1] or actual[2] != expected[2]:
                return False
        return True
    except Exception:
        return False
