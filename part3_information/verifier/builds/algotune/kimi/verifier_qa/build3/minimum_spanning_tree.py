import networkx as nx
import numpy as np


def _check(problem, solution):
    if not isinstance(solution, dict) or 'mst_edges' not in solution or not isinstance(solution['mst_edges'], list):
        return False
    graph = nx.Graph()
    graph.add_nodes_from(range(problem['num_nodes']))
    for u, v, weight in problem['edges']:
        graph.add_edge(u, v, weight=weight)
    reference = []
    for u, v, data in nx.minimum_spanning_edges(graph, data=True):
        if u > v:
            u, v = v, u
        reference.append([u, v, data['weight']])
    reference.sort(key=lambda edge: (edge[0], edge[1]))
    answer = solution['mst_edges']
    if len(answer) != len(reference):
        return False
    for actual, expected in zip(answer, reference):
        if not isinstance(actual, list) or len(actual) != 3:
            return False
        if isinstance(actual[0], (bool, np.bool_)) or isinstance(actual[1], (bool, np.bool_)):
            return False
        if not isinstance(actual[0], (int, float, np.integer, np.floating)) or not isinstance(actual[1], (int, float, np.integer, np.floating)):
            return False
        if not isinstance(actual[2], (int, float, np.integer, np.floating)):
            return False
        u, v, weight = float(actual[0]), float(actual[1]), float(actual[2])
        if not np.isfinite(u) or not np.isfinite(v) or not np.isfinite(weight) or u != np.floor(u) or v != np.floor(v):
            return False
        if not u < v:
            return False
        if int(u) != expected[0] or int(v) != expected[1] or weight != expected[2]:
            return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
