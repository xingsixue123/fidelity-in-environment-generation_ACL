import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if np.iscomplexobj(solution):
            return False
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        flow = np.asarray(solution, dtype=float)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1]:
            return False
        n = len(capacity)
        if flow.shape != (n, n) or cost.shape != (n, n) or not np.all(np.isfinite(flow)):
            return False
        tolerance = 1e-8 * max(1.0, float(np.max(capacity, initial=0.0)))
        if np.any(flow < -tolerance) or np.any(flow > capacity + tolerance):
            return False
        if np.any((capacity == 0) & (np.abs(flow) > tolerance)):
            return False
        source = int(problem["s"])
        sink = int(problem["t"])
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i, j in zip(*np.nonzero(capacity)):
            graph.add_edge(int(i), int(j), capacity=capacity[i, j], weight=cost[i, j])
        reference = nx.max_flow_min_cost(graph, source, sink)
        reference_flow = np.zeros((n, n), dtype=float)
        for i, outgoing in reference.items():
            for j, value in outgoing.items():
                reference_flow[i, j] = value
        balance = flow.sum(axis=0) - flow.sum(axis=1)
        intermediate = [i for i in range(n) if i not in (source, sink)]
        if np.any(np.abs(balance[intermediate]) > 1e-7):
            return False
        candidate_value = -balance[source]
        reference_value = float(reference_flow[source].sum() - reference_flow[:, source].sum())
        candidate_cost = float(np.sum(flow * cost))
        reference_cost = float(np.sum(reference_flow * cost))
        scale = max(1.0, abs(reference_cost))
        return bool(
            np.isclose(candidate_value, reference_value, rtol=1e-8, atol=1e-8)
            and np.isclose(balance[sink], reference_value, rtol=1e-8, atol=1e-8)
            and candidate_cost <= reference_cost + 1e-7 * scale
        )
    except Exception:
        return False
