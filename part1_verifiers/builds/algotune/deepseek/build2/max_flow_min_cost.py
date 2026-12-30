import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or cost.shape != capacity.shape:
            return False
        if not np.all(np.isfinite(capacity)) or not np.all(np.isfinite(cost)):
            return False
        n = capacity.shape[0]
        s = int(problem["s"])
        t = int(problem["t"])
        if s < 0 or s >= n or t < 0 or t >= n or s == t:
            return False

        flow = np.asarray(solution, dtype=float)
        if flow.shape != capacity.shape or not np.all(np.isfinite(flow)):
            return False
        cap_scale = max(1.0, float(np.max(np.abs(capacity))))
        tol = 1e-7 * cap_scale
        if np.any(flow < -tol):
            return False
        if np.any(np.abs(flow[capacity == 0]) > tol):
            return False
        if np.any(flow > capacity + tol):
            return False

        balance = flow.sum(axis=1) - flow.sum(axis=0)
        value = float(balance[s])
        if abs(value + float(balance[t])) > 1e-6 * max(1.0, abs(value)):
            return False
        for v in range(n):
            if v != s and v != t and abs(balance[v]) > 1e-6 * max(1.0, abs(value), cap_scale):
                return False

        true_graph = nx.DiGraph()
        reference_graph = nx.DiGraph()
        true_graph.add_nodes_from(range(n))
        reference_graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    true_graph.add_edge(i, j, capacity=float(capacity[i, j]), weight=float(cost[i, j]))
                    reference_graph.add_edge(i, j, capacity=float(capacity[i, j]), cost=float(cost[i, j]))
        true_flow = nx.max_flow_min_cost(true_graph, s, t)
        reference_flow = nx.max_flow_min_cost(reference_graph, s, t)
        reference_value = sum(true_flow.get(s, {}).values()) - sum(
            true_flow.get(u, {}).get(s, 0) for u in range(n)
        )
        true_cost = float(nx.cost_of_flow(true_graph, true_flow))
        reference_matrix = np.zeros((n, n), dtype=float)
        for u, row in reference_flow.items():
            for v, amount in row.items():
                reference_matrix[u, v] = float(amount)
        flow_cost = float(np.sum(cost * flow))
        if abs(value - float(reference_value)) > 1e-6 * max(1.0, abs(float(reference_value))):
            return False
        if flow_cost <= true_cost + 1e-6 * max(1.0, abs(true_cost)):
            return True
        return bool(np.allclose(flow, reference_matrix, rtol=1e-7, atol=1e-7 * cap_scale))
    except Exception:
        return False
