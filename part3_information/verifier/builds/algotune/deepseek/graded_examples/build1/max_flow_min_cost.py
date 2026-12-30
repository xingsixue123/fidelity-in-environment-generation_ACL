"""Validator for the maximum-flow minimum-cost task."""
import numpy as np
import networkx as nx


def _reference_flow(capacity, cost, s, t):
    n = len(capacity)
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for i in range(n):
        for j in range(n):
            if capacity[i][j] > 0:
                G.add_edge(i, j, capacity=capacity[i][j], cost=cost[i][j])
    flow = nx.max_flow_min_cost(G, s, t)
    F = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(n):
            if i in flow and j in flow[i]:
                F[i, j] = flow[i][j]
    return F


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1]:
            return False
        if cost.shape != capacity.shape:
            return False
        n = capacity.shape[0]
        s, t = int(problem["s"]), int(problem["t"])
        if not (0 <= s < n and 0 <= t < n and s != t):
            return False

        F = np.asarray(solution, dtype=float)
        if F.shape != (n, n):
            return False
        if not np.all(np.isfinite(F)):
            return False
        if np.any(F < -1e-6):
            return False
        tol = 1e-6
        if np.any(F > capacity + tol):
            return False

        net_out = F.sum(axis=1) - F.sum(axis=0)
        for i in range(n):
            if i not in (s, t) and abs(net_out[i]) > tol:
                return False
        value = float(net_out[s])
        if value < -tol:
            return False
        if abs(value + net_out[t]) > tol:
            return False

        ref = _reference_flow(capacity, cost, s, t)
        ref_value = float(ref.sum(axis=1)[s] - ref.sum(axis=0)[s])
        ref_cost = float(np.sum(ref * cost))
        my_cost = float(np.sum(F * cost))
        if abs(value - ref_value) > 1e-6 * max(1.0, abs(ref_value)):
            return False
        if abs(my_cost - ref_cost) > 1e-6 * max(1.0, abs(ref_cost)):
            return False
        return True
    except Exception:
        return False
