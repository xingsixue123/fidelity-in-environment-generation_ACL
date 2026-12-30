import networkx as nx
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        s = int(problem["s"])
        t = int(problem["t"])
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1] or cost.shape != capacity.shape:
            return False
        n = capacity.shape[0]
        if not np.all(np.isfinite(capacity)) or not np.all(np.isfinite(cost)):
            return False
        if np.any(capacity < -1e-9) or np.any(cost < -1e-9):
            return False
        if not (0 <= s < n and 0 <= t < n and s != t):
            return False
        flow = np.asarray(solution, dtype=float)
        if flow.shape != (n, n) or not np.all(np.isfinite(flow)):
            return False
        tol = 1e-7 * max(1.0, float(capacity.sum()))
        if np.any(flow < -tol) or np.any(flow > capacity + tol):
            return False
        if np.any(np.abs(flow[capacity <= 0]) > tol):
            return False

        net = flow.sum(axis=1) - flow.sum(axis=0)
        for v in range(n):
            if v not in (s, t) and abs(net[v]) > tol:
                return False
        value = float(net[s])
        if value < -tol or abs(net[t] + value) > tol:
            return False

        G = nx.DiGraph()
        G.add_nodes_from(range(n))
        for i in range(n):
            for j in range(n):
                if capacity[i, j] > 0:
                    G.add_edge(i, j, capacity=float(capacity[i, j]), cost=float(cost[i, j]))
        max_value = float(nx.maximum_flow_value(G, s, t))
        min_flow = nx.max_flow_min_cost(G, s, t)
        min_cost = float(sum(min_flow[i].get(j, 0.0) * cost[i, j] for i in min_flow for j in min_flow[i]))
        actual_cost = float(np.sum(flow * cost))
        val_tol = 1e-6 * max(1.0, max_value, abs(value))
        cost_tol = 1e-6 * max(1.0, abs(min_cost), abs(actual_cost))
        return abs(value - max_value) <= val_tol and abs(actual_cost - min_cost) <= cost_tol
    except Exception:
        return False
