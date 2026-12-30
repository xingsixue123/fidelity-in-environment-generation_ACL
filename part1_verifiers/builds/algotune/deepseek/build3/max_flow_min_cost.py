"""Validator for the maximum-flow / minimum-cost task."""
import numpy as np
import networkx as nx


def _reference(problem):
    cap = problem["capacity"]
    cost = problem["cost"]
    s = int(problem["s"])
    t = int(problem["t"])
    n = len(cap)
    G = nx.DiGraph()
    for i in range(n):
        G.add_node(i)
    for i in range(n):
        for j in range(n):
            if cap[i][j] > 0:
                G.add_edge(i, j, capacity=cap[i][j], cost=cost[i][j])
    ref_flow = nx.max_flow_min_cost(G, s, t)
    ref = np.zeros((n, n), dtype=float)
    for i, row in ref_flow.items():
        for j, val in row.items():
            ref[i, j] = val
    ref_cost = float(np.sum(np.asarray(cost, dtype=float) * ref))
    # The returned flow is a maximum flow, so its value is the max flow value.
    ref_value = float(ref.sum(axis=1)[s] - ref.sum(axis=0)[s])
    return ref_cost, ref_value


def is_solution(problem, solution) -> bool:
    try:
        cap = np.asarray(problem["capacity"], dtype=float)
        cost = np.asarray(problem["cost"], dtype=float)
        s = int(problem["s"])
        t = int(problem["t"])
        n = cap.shape[0]
        if cap.shape != (n, n) or cost.shape != (n, n):
            return False
        if s < 0 or s >= n or t < 0 or t >= n or s == t:
            return False

        flow = np.asarray(solution, dtype=float)
        if flow.shape != (n, n) or not np.all(np.isfinite(flow)):
            return False

        tol = 1e-6 * max(1.0, float(np.max(np.abs(cap))))
        if np.min(flow) < -tol:
            return False
        if np.any(flow > cap + tol):
            return False
        # No flow on non-edges (also prevents spurious reverse-edge flows).
        if np.any((cap <= 0) & (np.abs(flow) > tol)):
            return False

        # Flow conservation at all internal nodes.
        inflow = flow.sum(axis=0)
        outflow = flow.sum(axis=1)
        for v in range(n):
            if v == s or v == t:
                continue
            if abs(inflow[v] - outflow[v]) > tol:
                return False
        flow_value = float(outflow[s] - inflow[s])
        if abs(flow_value - (inflow[t] - outflow[t])) > tol:
            return False

        ref_cost, ref_value = _reference(problem)
        if not np.isfinite(ref_cost) or not np.isfinite(ref_value):
            return False
        if abs(flow_value - ref_value) > tol:
            return False

        user_cost = float(np.sum(cost * flow))
        if abs(user_cost - ref_cost) > 1e-4 * max(1.0, abs(ref_cost)) + tol:
            return False
        return True
    except Exception:
        return False
