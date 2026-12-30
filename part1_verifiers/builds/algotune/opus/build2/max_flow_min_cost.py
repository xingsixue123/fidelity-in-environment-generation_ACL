"""Validator for the max_flow_min_cost task.

Solution: an n x n flow matrix F.  Accepted iff
  * 0 <= F[i][j] <= capacity[i][j] (so F is 0 wherever there is no edge, including i == j),
  * flow is conserved at every node other than s and t,
  * the net flow out of s equals the maximum flow value, and
  * the total cost sum(cost[i][j] * F[i][j]) equals the minimum cost among maximum flows.
Fractional flows are allowed (any optimal LP flow is a valid flow).  The optimum is computed exactly with
OR-tools SimpleMinCostFlow (integral data) or networkx.max_flow_min_cost (the reference) otherwise.
"""
import numbers

import numpy as np

ATOL = 1e-6      # absolute tolerance on capacities / conservation / flow value (data are integers)
COST_RTOL = 1e-9


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _optimum(cap, cost, s, t):
    """Return (max_flow_value, min_cost)."""
    n = cap.shape[0]
    ii, jj = np.nonzero(cap > 0)
    integral = bool(np.all(cap == np.round(cap)) and np.all(cost[ii, jj] == np.round(cost[ii, jj])))
    if integral and s != t:
        from ortools.graph.python import min_cost_flow
        smcf = min_cost_flow.SimpleMinCostFlow()
        smcf.add_arcs_with_capacity_and_unit_cost(
            ii.astype(np.int64), jj.astype(np.int64),
            np.round(cap[ii, jj]).astype(np.int64), np.round(cost[ii, jj]).astype(np.int64))
        big = int(np.round(cap[s, :].sum())) + 1      # more than any s-t flow can carry
        for v in range(n):
            smcf.set_node_supply(v, 0)
        smcf.set_node_supply(s, big)
        smcf.set_node_supply(t, -big)
        status = smcf.solve_max_flow_with_min_cost()
        if status == smcf.OPTIMAL:
            return float(smcf.maximum_flow()), float(smcf.optimal_cost())
    import networkx as nx
    G = nx.DiGraph()
    G.add_nodes_from(range(n))
    for i, j in zip(ii.tolist(), jj.tolist()):
        G.add_edge(i, j, capacity=cap[i, j], weight=cost[i, j])
    flow = nx.max_flow_min_cost(G, s, t)
    value = sum(flow[s][v] for v in flow[s]) - sum(flow[u][s] for u in G.predecessors(s))
    c = sum(flow[u][v] * cost[u, v] for u in flow for v in flow[u])
    return float(value), float(c)


def _check(problem, solution):
    cap = _real_array(problem["capacity"])
    cost = _real_array(problem["cost"])
    s, t = int(problem["s"]), int(problem["t"])
    if cap is None or cost is None or cap.ndim != 2 or cap.shape[0] != cap.shape[1] or cost.shape != cap.shape:
        return False
    n = cap.shape[0]
    F = _real_array(solution)
    if F is None or F.shape != (n, n) or not np.all(np.isfinite(F)):
        return False
    if n == 0:
        return True

    # capacity constraints (F must be zero where capacity is zero / no edge)
    if np.any(F < -ATOL) or np.any(F > np.maximum(cap, 0.0) + ATOL):
        return False

    net_out = F.sum(axis=1) - F.sum(axis=0)
    mask = np.ones(n, dtype=bool)
    mask[s] = False
    mask[t] = False
    if np.any(np.abs(net_out[mask]) > ATOL * max(1, n)):
        return False

    value = float(net_out[s])
    sol_cost = float(np.sum(F * cost))
    opt_value, opt_cost = _optimum(cap, cost, s, t)
    if not (abs(value - opt_value) <= ATOL * max(1, n)):
        return False
    if not (sol_cost <= opt_cost + COST_RTOL * max(1.0, abs(opt_cost)) + ATOL * float(np.abs(cost).max(initial=0.0)) * n):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
