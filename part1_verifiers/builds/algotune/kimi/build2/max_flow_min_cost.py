import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        flow = np.asarray(solution, dtype=float)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1]:
            return False
        n = len(capacity)
        if cost.shape != (n, n) or flow.shape != (n, n):
            return False
        if not np.all(np.isfinite(flow)) or np.any(flow < -1e-8):
            return False
        if np.any(flow > capacity + 1e-8) or np.any((capacity == 0) & (flow > 1e-8)):
            return False
        source = int(problem["s"])
        sink = int(problem["t"])
        if not 0 <= source < n or not 0 <= sink < n or source == sink:
            return False
        balance = flow.sum(axis=0) - flow.sum(axis=1)
        internal = [i for i in range(n) if i not in (source, sink)]
        if np.any(np.abs(balance[internal]) > 1e-7):
            return False
        if abs(balance[source] + balance[sink]) > 1e-7:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=int(capacity[i, j]), cost=int(cost[i, j]))
        reference_dict = nx.max_flow_min_cost(graph, source, sink)
        reference = np.zeros((n, n))
        for i, outgoing in reference_dict.items():
            for j, value in outgoing.items():
                reference[i, j] = value
        value = -float(balance[source])
        reference_value = float(reference[source].sum() - reference[:, source].sum())
        if not np.isclose(value, reference_value, rtol=1e-8, atol=1e-7):
            return False
        candidate_cost = float(np.sum(cost * flow))
        reference_cost = float(np.sum(cost * reference))
        return candidate_cost <= reference_cost + 1e-7 * max(1.0, abs(reference_cost))
    except BaseException:
        return False
