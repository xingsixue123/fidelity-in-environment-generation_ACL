"""Validator for the max_flow_min_cost task.

The answer is an n x n flow matrix F.  We require
  * 0 <= F[i][j] <= capacity[i][j] (so no flow on non-edges), finite numbers;
  * flow conservation at every node other than s and t;
  * the flow value (net outflow of s) equals the maximum s-t flow value;
  * the total cost sum(cost * F) equals the minimum cost among maximum flows.
Fractional flows are allowed (tolerance 1e-6 relative); the optimum is computed with OR-tools min-cost-flow for
integer data and with a HiGHS LP otherwise.  Any optimal flow is accepted.
"""
import numpy as np

TOL = 1e-6


def _matrix(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    try:
        arr = np.asarray(x)
        if arr.dtype == object or arr.dtype.kind not in "biuf":
            arr = np.asarray(x, dtype=np.float64)
        arr = np.asarray(arr, dtype=np.float64)
    except Exception:
        return None
    if arr.shape != (n, n) or not np.all(np.isfinite(arr)):
        return None
    return arr


def _optimum_int(cap, cost, s, t):
    """Max flow value and min cost of a max flow (integer data) via OR-tools."""
    from ortools.graph.python import max_flow, min_cost_flow
    I, J = np.nonzero(cap > 0)
    mf = max_flow.SimpleMaxFlow()
    mf.add_arcs_with_capacity(I.astype(np.int32), J.astype(np.int32), cap[I, J].astype(np.int64))
    if mf.solve(int(s), int(t)) != mf.OPTIMAL:
        return None
    value = int(mf.optimal_flow())
    if value == 0:
        return 0.0, 0.0
    mcf = min_cost_flow.SimpleMinCostFlow()
    mcf.add_arcs_with_capacity_and_unit_cost(I.astype(np.int32), J.astype(np.int32),
                                             cap[I, J].astype(np.int64), cost[I, J].astype(np.int64))
    mcf.set_node_supply(int(s), value)
    mcf.set_node_supply(int(t), -value)
    if mcf.solve() != mcf.OPTIMAL:
        return None
    return float(value), float(mcf.optimal_cost())


def _optimum_lp(cap, cost, s, t):
    """Same quantities for non-integer data via two LPs (scipy/HiGHS)."""
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix
    n = cap.shape[0]
    I, J = np.nonzero(cap > 0)
    m = len(I)
    if m == 0:
        return 0.0, 0.0
    rows = np.concatenate([I, J])
    cols = np.concatenate([np.arange(m), np.arange(m)])
    vals = np.concatenate([-np.ones(m), np.ones(m)])  # inflow - outflow
    Aeq_full = coo_matrix((vals, (rows, cols)), shape=(n, m)).tocsr()
    keep = [v for v in range(n) if v != s and v != t]
    Aeq = Aeq_full[keep]
    beq = np.zeros(len(keep))
    out_s = np.zeros(m)
    out_s[I == s] += 1.0
    out_s[J == s] -= 1.0
    bounds = list(zip(np.zeros(m), cap[I, J]))
    r1 = linprog(-out_s, A_eq=Aeq if len(keep) else None, b_eq=beq if len(keep) else None, bounds=bounds,
                 method="highs")
    if r1.status != 0:
        return None
    value = -r1.fun
    A2 = Aeq_full[keep + [s]] if len(keep) else Aeq_full[[s]]
    b2 = np.concatenate([beq, [-value]])
    r2 = linprog(cost[I, J], A_eq=A2, b_eq=b2, bounds=bounds, method="highs")
    if r2.status != 0:
        return value, None
    return float(value), float(r2.fun)


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    cap = np.asarray(problem["capacity"], dtype=np.float64)
    cost = np.asarray(problem["cost"], dtype=np.float64)
    s, t = int(problem["s"]), int(problem["t"])
    n = cap.shape[0]
    if cap.shape != (n, n) or cost.shape != (n, n):
        return False
    F = _matrix(solution, n)
    if F is None:
        return False
    if n == 0:
        return True
    scale = max(1.0, float(np.max(np.abs(cap))))
    tol = TOL * scale
    if np.any(F < -tol) or np.any(F > cap + tol):
        return False
    if np.any((cap <= 0) & (np.abs(F) > tol)):
        return False
    net_out = F.sum(axis=1) - F.sum(axis=0)
    mask = np.ones(n, dtype=bool)
    mask[s] = False
    mask[t] = False
    if np.any(np.abs(net_out[mask]) > tol * max(1.0, np.sqrt(n))):
        return False
    value = float(net_out[s])

    integral = (np.all(cap == np.round(cap)) and np.all(cost == np.round(cost))
                and np.max(np.abs(cap)) < 2 ** 52 and np.max(np.abs(cost)) < 2 ** 52)
    opt = _optimum_int(cap, cost, s, t) if integral else None
    if opt is None:
        opt = _optimum_lp(cap, cost, s, t)
    if opt is None or opt[1] is None:
        return False
    best_value, best_cost = opt
    if abs(value - best_value) > tol * max(1.0, np.sqrt(n)):
        return False
    total_cost = float(np.sum(cost * F))
    return total_cost <= best_cost + 1e-7 * max(1.0, abs(best_cost))
