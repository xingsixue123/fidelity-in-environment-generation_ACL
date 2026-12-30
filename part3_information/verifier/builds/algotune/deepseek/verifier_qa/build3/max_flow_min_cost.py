import networkx as nx
import numpy as np


def _reference(problem):
    capacity = np.asarray(problem['capacity'], dtype=float)
    cost = np.asarray(problem['cost'], dtype=float)
    s = int(problem['s'])
    t = int(problem['t'])
    n = capacity.shape[0]
    if capacity.shape != (n, n) or cost.shape != (n, n):
        return None
    if not (0 <= s < n and 0 <= t < n):
        return None

    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    for i in range(n):
        for j in range(n):
            if capacity[i, j] > 0:
                G.add_edge(i, j, capacity=float(capacity[i, j]), cost=float(cost[i, j]))

    try:
        flow = nx.max_flow_min_cost(G, s, t)
    except Exception:
        return None

    value = 0.0
    ref_cost = 0.0
    for u, v, data in G.edges(data=True):
        f = float(flow.get(u, {}).get(v, 0.0))
        if u == s:
            value += f
        if v == s:
            value -= f
        ref_cost += f * float(data['cost'])
    return value, ref_cost


def is_solution(problem, solution) -> bool:
    try:
        capacity = np.asarray(problem['capacity'], dtype=float)
        cost = np.asarray(problem['cost'], dtype=float)
        if capacity.ndim != 2 or capacity.shape[0] != capacity.shape[1]:
            return False
        n = capacity.shape[0]
        if cost.shape != (n, n):
            return False
        s = int(problem['s'])
        t = int(problem['t'])
        if not (0 <= s < n and 0 <= t < n):
            return False
        if not (np.all(np.isfinite(capacity)) and np.all(np.isfinite(cost))):
            return False

        flow = np.asarray(solution, dtype=float)
        if flow.shape != (n, n) or not np.all(np.isfinite(flow)):
            return False
        tol = 1e-5

        if np.any(flow < -tol):
            return False
        if np.any(flow - capacity > tol):
            return False
        if np.any(np.abs(np.diag(flow)) > tol):
            return False

        # Conservation at internal nodes.
        for v in range(n):
            if v == s or v == t:
                continue
            balance = float(np.sum(flow[:, v]) - np.sum(flow[v, :]))
            if abs(balance) > tol:
                return False

        net_source = float(np.sum(flow[s, :]) - np.sum(flow[:, s]))
        net_sink = float(np.sum(flow[:, t]) - np.sum(flow[t, :]))
        if abs(net_source - net_sink) > tol:
            return False

        ref = _reference(problem)
        if ref is None:
            return False
        ref_value, ref_cost = ref

        if net_source < ref_value - tol:
            return False
        total_cost = float(np.sum(cost * flow))
        if total_cost > ref_cost + tol:
            return False
        return True
    except Exception:
        return False
