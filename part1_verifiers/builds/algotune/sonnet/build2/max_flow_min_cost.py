"""Validator for max_flow_min_cost.

solution: n x n matrix of flows.  Checks: finite, 0 <= f_ij <= cap_ij (so nothing on non-edges), flow conservation at every
node except s and t, net flow out of s == net flow into t == the maximum flow value, and total cost sum cost_ij f_ij equals
the minimum cost among maximum flows (computed independently with networkx).  Fractional flows are allowed
(tolerance 1e-6) since the optimum is integral but an LP-based answer may carry rounding noise.
"""
import numpy as np


def _matrix(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USVc":
        raise ValueError
    a = a.astype(float)
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _lp_min_cost(cap, cost, s, t, value):
    """Fallback for non-integral data: LP for the minimum cost of an s-t flow of the given value."""
    import scipy.sparse as sp
    from scipy.optimize import linprog
    n = cap.shape[0]
    ii, jj = np.nonzero(cap > 0)
    m = len(ii)
    A = sp.lil_matrix((n, m))
    for e, (i, j) in enumerate(zip(ii, jj)):
        A[i, e] += 1.0
        A[j, e] -= 1.0
    b = np.zeros(n)
    b[s] = value
    b[t] = -value
    res = linprog(cost[ii, jj], A_eq=A.tocsr(), b_eq=b, bounds=list(zip([0.0] * m, cap[ii, jj])), method="highs")
    if res.status != 0:
        raise RuntimeError("lp failed")
    return float(res.fun)


def _check(problem, solution):
    import networkx as nx

    cap = np.asarray(problem["capacity"], dtype=float)
    cost = np.asarray(problem["cost"], dtype=float)
    s = int(problem["s"])
    t = int(problem["t"])
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    if not (0 <= s < n and 0 <= t < n) or s == t:
        return False
    F = _matrix(solution, n)
    tol = 1e-6
    if np.any(F < -tol) or np.any(F > cap + tol * np.maximum(1.0, cap)):
        return False
    F = np.clip(F, 0.0, None)

    # reference optimum: max flow value, then minimum cost among maximum flows
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    ii, jj = np.nonzero(cap > 0)
    integral = bool(np.all(cap == np.round(cap)) and np.all(cost == np.round(cost)))
    for i, j in zip(ii.tolist(), jj.tolist()):
        if integral:
            G.add_edge(i, j, capacity=int(cap[i, j]), cost=int(cost[i, j]))
        else:
            G.add_edge(i, j, capacity=float(cap[i, j]))
    maxval = nx.maximum_flow_value(G, s, t)
    if integral:
        flow = nx.max_flow_min_cost(G, s, t)
        best = 0
        for i, row in flow.items():
            for j, f in row.items():
                best += int(cost[i, j]) * f
    else:
        best = _lp_min_cost(cap, cost, s, t, float(maxval))

    # feasibility of the submitted flow
    out = F.sum(axis=1)
    inn = F.sum(axis=0)
    net = out - inn
    mask = np.ones(n, dtype=bool)
    mask[[s, t]] = False
    if np.any(np.abs(net[mask]) > tol * max(1.0, float(cap.max()))):
        return False
    if abs(net[s] - maxval) > tol * max(1.0, maxval) or abs(-net[t] - maxval) > tol * max(1.0, maxval):
        return False
    c = float(np.sum(cost * F))
    return abs(c - best) <= 1e-6 * max(1.0, abs(best))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
