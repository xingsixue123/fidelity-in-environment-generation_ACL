"""Validator for the max_flow_min_cost task.

The submitted n x n matrix F is accepted iff it is a feasible s-t flow of maximum value and minimum cost:
  * finite numbers (fractional flows are allowed), 0 <= F_ij <= capacity_ij (F_ij = 0 where capacity_ij = 0);
  * conservation at every node other than s and t;
  * net outflow of s equals the maximum flow value;
  * total cost sum_ij cost_ij F_ij equals the minimum cost among maximum flows.
Max-flow value and min cost are computed exactly with OR-tools (integer data) or networkx (fallback).
Absolute tolerance: 1e-6 * max(1, max capacity) per flow quantity, 1e-6 * max(1, |min cost|) on the cost.
"""
import numbers

import numpy as np


def _as_real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "iuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def _optimum_ortools(cap, cost, s, t):
    from ortools.graph.python import max_flow, min_cost_flow
    I, J = np.nonzero(cap > 0)
    if I.size == 0:
        return 0.0, 0.0
    mf = max_flow.SimpleMaxFlow()
    mf.add_arcs_with_capacity(I.astype(np.int32), J.astype(np.int32), cap[I, J].astype(np.int64))
    if mf.solve(int(s), int(t)) != mf.OPTIMAL:
        return None
    F = int(mf.optimal_flow())
    if F == 0:
        return 0.0, 0.0
    mcf = min_cost_flow.SimpleMinCostFlow()
    mcf.add_arcs_with_capacity_and_unit_cost(I.astype(np.int32), J.astype(np.int32),
                                             cap[I, J].astype(np.int64), cost[I, J].astype(np.int64))
    n = cap.shape[0]
    supplies = np.zeros(n, dtype=np.int64)
    supplies[s] += F
    supplies[t] -= F
    mcf.set_nodes_supplies(np.arange(n, dtype=np.int32), supplies)
    if mcf.solve() != mcf.OPTIMAL:
        return None
    return float(F), float(mcf.optimal_cost())


def _optimum_networkx(cap, cost, s, t):
    import networkx as nx
    n = cap.shape[0]
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for i, j in zip(*np.nonzero(cap > 0)):
        G.add_edge(int(i), int(j), capacity=float(cap[i, j]), weight=float(cost[i, j]))
    flow = nx.max_flow_min_cost(G, s, t)
    value = sum(flow[s].values()) - sum(flow[u][s] for u in G.predecessors(s))
    total = nx.cost_of_flow(G, flow)
    return float(value), float(total)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    cap = np.asarray(problem["capacity"], dtype=np.float64)
    cost = np.asarray(problem["cost"], dtype=np.float64)
    s, t = int(problem["s"]), int(problem["t"])
    if cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    F = _as_real_array(solution)
    if F is None or F.shape != (n, n):
        return False
    tol = 1e-6 * max(1.0, float(np.max(np.abs(cap))) if cap.size else 1.0)

    # capacity constraints (no flow on non-edges, including the diagonal)
    if np.any(F < -tol) or np.any(F > np.maximum(cap, 0.0) + tol):
        return False
    # conservation
    net_out = F.sum(axis=1) - F.sum(axis=0)
    inner = np.ones(n, dtype=bool)
    inner[[s, t]] = False
    if s == t:
        return bool(np.all(np.abs(net_out) <= n * tol) and np.all(np.abs(F) <= tol))
    if np.any(np.abs(net_out[inner]) > n * tol):
        return False

    integral = (np.all(cap == np.round(cap)) and np.all(cost == np.round(cost))
                and np.all(cap >= 0) and np.all(np.abs(cap) < 2 ** 40) and np.all(np.abs(cost) < 2 ** 40))
    opt = _optimum_ortools(cap, cost, s, t) if integral else None
    if opt is None:
        opt = _optimum_networkx(cap, cost, s, t)
    value, min_cost = opt
    if abs(net_out[s] - value) > n * tol:
        return False
    sub_cost = float(np.sum(cost * F))
    return bool(sub_cost <= min_cost + 1e-6 * max(1.0, abs(min_cost)) + n * tol * float(np.max(np.abs(cost))))
