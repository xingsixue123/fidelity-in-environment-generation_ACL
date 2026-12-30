"""Validator for the max_flow_min_cost task.

The answer is an n x n flow matrix.  It must be a feasible flow (0 <= f <= capacity on
every arc, zero where capacity is zero, conservation at every node other than s and t),
its value (net outflow of s) must equal the maximum flow value, and its cost
sum(cost * flow) must equal the minimum cost among maximum flows.  Any optimal flow is
accepted (fractional optimal flows too); tolerances are 1e-6 (relative to the
capacity/cost scale).  The optimum is computed with scipy's maximum_flow and OR-tools'
min-cost-flow on the integer data (networkx max_flow_min_cost as a fallback for
non-integer data).
"""
import numpy as np


def _real_matrix(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind not in "iuf":
        return None
    a = np.array(a0, dtype=np.float64)
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        return None
    return a


def _optimum_int(cap, cost, s, t):
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import maximum_flow

    n = cap.shape[0]
    if s == t:
        return 0.0, 0.0
    mf = int(maximum_flow(csr_matrix(cap.astype(np.int32)), int(s), int(t)).flow_value)
    if mf == 0:
        return 0.0, 0.0
    from ortools.graph.python import min_cost_flow

    smcf = min_cost_flow.SimpleMinCostFlow()
    I, J = np.nonzero(cap)
    smcf.add_arcs_with_capacity_and_unit_cost(
        I.astype(np.int32), J.astype(np.int32), cap[I, J].astype(np.int64),
        cost[I, J].astype(np.int64))
    supplies = np.zeros(n, dtype=np.int64)
    supplies[s] = mf
    supplies[t] = -mf
    smcf.set_nodes_supplies(np.arange(n, dtype=np.int32), supplies)
    st = smcf.solve()
    if st != smcf.OPTIMAL:
        raise RuntimeError("min cost flow failed")
    return float(mf), float(smcf.optimal_cost())


def _optimum_nx(cap, cost, s, t):
    import networkx as nx

    n = cap.shape[0]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for i, j in zip(*np.nonzero(cap)):
        G.add_edge(int(i), int(j), capacity=float(cap[i, j]), weight=float(cost[i, j]))
    flow = nx.max_flow_min_cost(G, s, t)
    val = sum(flow[s].values()) - sum(flow[u].get(s, 0) for u in flow)
    c = nx.cost_of_flow(G, flow)
    return float(val), float(c)


def _check(problem, solution):
    cap = np.asarray(problem["capacity"], dtype=np.float64)
    cost = np.asarray(problem["cost"], dtype=np.float64)
    s = int(problem["s"])
    t = int(problem["t"])
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    if isinstance(solution, dict):
        return False
    F = _real_matrix(solution, n)
    if F is None:
        return False
    if n == 0:
        return True
    scale = max(1.0, float(np.max(np.abs(cap))))
    tol = 1e-6 * scale
    # capacity constraints (arcs with zero capacity must carry no flow)
    if np.any(F < -tol) or np.any(F > cap + tol):
        return False
    # conservation
    net_out = F.sum(axis=1) - F.sum(axis=0)
    mask = np.ones(n, dtype=bool)
    mask[s] = False
    mask[t] = False
    if np.any(np.abs(net_out[mask]) > tol * n):
        return False
    value = float(net_out[s])
    total_cost = float(np.sum(cost * F))

    integral = bool(np.all(cap == np.round(cap)) and np.all(cost == np.round(cost))
                    and np.all(cap >= 0))
    if integral:
        mf, mc = _optimum_int(cap, cost, s, t)
    else:
        mf, mc = _optimum_nx(cap, cost, s, t)
    if abs(value - mf) > tol * max(1, n):
        return False
    cscale = max(1.0, abs(mc), float(np.max(np.abs(cost))))
    if total_cost > mc + 1e-6 * cscale:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
