import numpy as np
import networkx as nx


def _graph(problem):
    cap = np.asarray(problem['capacity'], dtype=float)
    cost = np.asarray(problem['cost'], dtype=float)
    n = cap.shape[0]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for i in range(n):
        for j in range(n):
            if cap[i, j] > 0:
                G.add_edge(i, j, capacity=float(cap[i, j]), weight=float(cost[i, j]))
    return G, int(problem['s']), int(problem['t']), cap, cost


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        cap = np.asarray(problem['capacity'], dtype=float)
        cost = np.asarray(problem['cost'], dtype=float)
        if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
            return False
        if not (np.all(np.isfinite(cap)) and np.all(np.isfinite(cost))):
            return False
        if np.any(cap < 0):
            return False
        n = cap.shape[0]
        s, t = int(problem['s']), int(problem['t'])
        if not (0 <= s < n and 0 <= t < n and s != t):
            return False
        f = np.asarray(solution, dtype=float)
        if f.shape != (n, n) or not np.all(np.isfinite(f)):
            return False
        if np.any(f < -1e-9):
            return False
        # Flow only on existing edges and capacity respected.
        tol = 1e-6 * (1.0 + float(np.max(cap)))
        if np.any(f > cap + tol):
            return False
        if np.any(np.abs(f[cap <= 0]) > tol):
            return False
        bal = f.sum(axis=1) - f.sum(axis=0)  # outflow - inflow
        for v in range(n):
            if v == s or v == t:
                continue
            if abs(bal[v]) > tol:
                return False
        if bal[s] < -tol:
            return False
        value = float(bal[s])
        G, _, _, _, _ = _graph(problem)
        try:
            maxval = float(nx.maximum_flow_value(G, s, t))
            ref_flow = nx.max_flow_min_cost(G, s, t)
            ref_cost = 0.0
            for i in ref_flow:
                for j, fv in ref_flow[i].items():
                    ref_cost += float(G[i][j]['weight']) * float(fv)
        except Exception:
            return False
        ctol = 1e-6 * (1.0 + abs(maxval))
        if abs(value - maxval) > ctol:
            return False
        # Only existing-edge costs matter.
        total_cost = float(np.sum(cost * f))
        if total_cost > ref_cost + 1e-5 * (1.0 + abs(ref_cost)):
            return False
        return True
    except Exception:
        return False
