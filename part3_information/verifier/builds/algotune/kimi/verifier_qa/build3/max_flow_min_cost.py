import networkx as nx
import numpy as np


def _check(problem, solution):
    capacity = np.asarray(problem['capacity'], dtype=float)
    costs = np.asarray(problem['cost'], dtype=float)
    flow = np.asarray(solution, dtype=float)
    if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or costs.shape != capacity.shape or flow.shape != capacity.shape:
        return False
    if not all(np.all(np.isfinite(x)) for x in (capacity, costs, flow)):
        return False
    n = len(capacity)
    source, sink = int(problem['s']), int(problem['t'])
    if source == sink or not (0 <= source < n and 0 <= sink < n):
        return False
    if np.any(flow < -1e-5) or np.any(flow > capacity + 1e-5):
        return False
    if np.any(np.abs(np.diag(flow)) > 1e-5):
        return False
    for i in range(n):
        for j in range(i + 1, n):
            if flow[i, j] > 1e-5 and flow[j, i] > 1e-5:
                return False
    net = np.sum(flow, axis=1) - np.sum(flow, axis=0)
    for node in range(n):
        if node not in (source, sink) and abs(net[node]) > 1e-5:
            return False
    total = float(net[source])
    if total < -1e-5 or abs(net[sink] + total) > 1e-5:
        return False
    graph = nx.DiGraph()
    graph.add_nodes_from(range(n))
    for i in range(n):
        for j in range(n):
            if capacity[i, j] > 0:
                graph.add_edge(i, j, capacity=float(capacity[i, j]), cost=float(costs[i, j]))
    reference = nx.max_flow_min_cost(graph, source, sink)
    reference_flow = np.zeros((n, n), dtype=float)
    for i, outgoing in reference.items():
        for j, value in outgoing.items():
            reference_flow[i, j] = value
    reference_total = float(np.sum(reference_flow[source, :]) - np.sum(reference_flow[:, source]))
    reference_cost = float(np.sum(reference_flow * costs))
    if total < reference_total - 1e-5:
        return False
    return bool(float(np.sum(flow * costs)) <= reference_cost + 1e-5)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
