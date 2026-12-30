import numpy as np
import networkx as nx


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        n = capacity.shape[0]
        if capacity.ndim != 2 or capacity.shape != (n, n) or cost.shape != (n, n):
            return False
        if not (np.all(np.isfinite(capacity)) and np.all(np.isfinite(cost))):
            return False
        s = int(problem["s"])
        t = int(problem["t"])
        if s < 0 or s >= n or t < 0 or t >= n or s == t:
            return False
        flow = np.asarray(solution, dtype=float)
        if flow.shape != (n, n) or not np.all(np.isfinite(flow)):
            return False
        tol = 1e-6 * max(1.0, float(np.max(np.abs(capacity))))
        if np.any(flow < -tol):
            return False
        if np.any(flow > capacity + tol):
            return False
        outflow = flow.sum(axis=1)
        inflow = flow.sum(axis=0)
        for v in range(n):
            if v != s and v != t:
                if abs(outflow[v] - inflow[v]) > tol:
                    return False
        value = float(outflow[s] - inflow[s])
        if abs((inflow[t] - outflow[t]) - value) > tol:
            return False
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    graph.add_edge(i, j, capacity=float(capacity[i, j]), weight=float(cost[i, j]))
        max_value = nx.maximum_flow_value(graph, s, t)
        if not np.isfinite(max_value) or abs(value - max_value) > tol:
            return False
        reference_flow = nx.max_flow_min_cost(graph, s, t)
        reference_cost = nx.cost_of_flow(graph, reference_flow)
        solution_cost = float(np.sum(flow * cost))
        return abs(solution_cost - reference_cost) <= 1e-5 * max(1.0, abs(reference_cost)) + 1e-6
    except Exception:
        return False
