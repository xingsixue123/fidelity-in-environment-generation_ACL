import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) and type(solution) is not np.ndarray:
            return False
        raw = np.asarray(solution)
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost_matrix = np.asarray(problem["cost"], dtype=float)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or raw.shape != capacity.shape or raw.dtype.kind not in "biuf":
            return False
        flow = np.asarray(raw, dtype=float)
        if not np.all(np.isfinite(flow)):
            return False
        tolerance = 1e-5
        n = len(capacity)
        source = int(problem["s"])
        sink = int(problem["t"])
        if np.any(flow < -tolerance) or np.any(flow > capacity + tolerance) or np.any(np.abs(np.diag(flow)) > tolerance):
            return False
        if np.any((flow > tolerance) & (flow.T > tolerance)):
            return False
        balance = np.sum(flow, axis=1) - np.sum(flow, axis=0)
        internal = np.ones(n, dtype=bool)
        internal[[source, sink]] = False
        if np.any(np.abs(balance[internal]) > tolerance):
            return False
        if abs(balance[source] + balance[sink]) > tolerance:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=float(capacity[i, j]), cost=float(cost_matrix[i, j]))
        reference_flow = nx.max_flow_min_cost(graph, source, sink)
        reference_value = sum(reference_flow[source].values()) - sum(reference_flow[u].get(source, 0) for u in reference_flow)
        reference_cost = sum(flows[j] * graph[i][j]["cost"] for i, flows in reference_flow.items() for j in flows)
        candidate_value = balance[source]
        candidate_cost = float(np.sum(flow * cost_matrix))
        return bool(candidate_value >= reference_value - tolerance and candidate_cost <= reference_cost + tolerance)
    except Exception:
        return False
