"""Validator for the capacitated_facility_location task.

Solution: {"objective_value": float, "facility_status": n booleans, "assignments": n x m 0/1 matrix}.
Accepted iff
  * facility_status entries are booleans / 0 / 1 and assignments entries are 0/1 (within 1e-6),
  * every customer is assigned to exactly one facility, only to open facilities,
  * every facility respects its capacity  sum_j d_j x_ij <= s_i y_i  (1e-6 relative slack),
  * the reported objective_value matches the objective recomputed from y and x (1e-6 relative), and
  * the recomputed objective is optimal: <= P * (1 + 1e-4) where P is the best objective found by HiGHS
    (scipy.optimize.milp, same model as the reference, HiGHS default relative MIP gap 1e-4).  The 1e-4
    matches the optimality guarantee of the reference itself.
"""
import numbers

import numpy as np

BIN_TOL = 1e-6
CAP_RTOL = 1e-6
OBJ_REPORT_RTOL = 1e-6
OPT_RTOL = 1e-4


def _real_array(x, allow_bool=False):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind == "b":
        return a.astype(np.float64) if allow_bool else None
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)):
                if not allow_bool:
                    return None
            elif not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _best_objective(f, s, d, c):
    """Solve the CFLP MIP with HiGHS (scipy.optimize.milp); return the best primal objective."""
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import coo_matrix, vstack
    n, m = c.shape
    nv = n + n * m                      # y_0..y_{n-1}, then x_ij at n + i*m + j
    obj = np.concatenate([f, c.ravel()])
    xidx = (n + np.arange(n * m)).reshape(n, m)
    # sum_i x_ij = 1
    rows = np.repeat(np.arange(m), n)
    cols = xidx.T.ravel()
    A1 = coo_matrix((np.ones(n * m), (rows, cols)), shape=(m, nv))
    # sum_j d_j x_ij - s_i y_i <= 0
    rows2 = np.concatenate([np.repeat(np.arange(n), m), np.arange(n)])
    cols2 = np.concatenate([xidx.ravel(), np.arange(n)])
    vals2 = np.concatenate([np.tile(d, n), -s])
    A2 = coo_matrix((vals2, (rows2, cols2)), shape=(n, nv))
    # x_ij - y_i <= 0
    k = n * m
    rows3 = np.concatenate([np.arange(k), np.arange(k)])
    cols3 = np.concatenate([xidx.ravel(), np.repeat(np.arange(n), m)])
    vals3 = np.concatenate([np.ones(k), -np.ones(k)])
    A3 = coo_matrix((vals3, (rows3, cols3)), shape=(k, nv))
    A = vstack([A1, A2, A3]).tocsr()
    lb = np.concatenate([np.ones(m), np.full(n, -np.inf), np.full(k, -np.inf)])
    ub = np.concatenate([np.ones(m), np.zeros(n), np.zeros(k)])
    res = milp(obj, constraints=LinearConstraint(A, lb, ub), integrality=np.ones(nv),
               bounds=Bounds(np.zeros(nv), np.ones(nv)), options={"mip_rel_gap": 1e-4})
    if res.x is None or not np.isfinite(res.fun):
        return None
    return float(res.fun)


def _check(problem, solution):
    f = np.asarray(problem["fixed_costs"], dtype=np.float64).ravel()
    s = np.asarray(problem["capacities"], dtype=np.float64).ravel()
    d = np.asarray(problem["demands"], dtype=np.float64).ravel()
    c = np.asarray(problem["transportation_costs"], dtype=np.float64)
    n, m = f.size, d.size
    if c.shape != (n, m) or s.size != n:
        return False
    if not isinstance(solution, dict):
        return False
    for key in ("objective_value", "facility_status", "assignments"):
        if key not in solution:
            return False

    y = _real_array(solution["facility_status"], allow_bool=True)
    X = _real_array(solution["assignments"], allow_bool=True)
    if y is None or X is None or y.shape != (n,) or X.shape != (n, m):
        return False
    if not (np.all(np.isfinite(y)) and np.all(np.isfinite(X))):
        return False
    yr, Xr = np.rint(y), np.rint(X)
    if np.max(np.abs(y - yr), initial=0.0) > BIN_TOL or np.max(np.abs(X - Xr), initial=0.0) > BIN_TOL:
        return False
    if np.any((yr != 0) & (yr != 1)) or np.any((Xr != 0) & (Xr != 1)):
        return False

    if m > 0 and np.any(Xr.sum(axis=0) != 1):
        return False                                   # each customer exactly once
    if np.any((Xr > 0) & (yr[:, None] == 0)):
        return False                                   # only open facilities serve
    load = Xr @ d
    if np.any(load > s * yr + CAP_RTOL * np.maximum(1.0, np.abs(s))):
        return False                                   # capacity

    obj = float(f @ yr + np.sum(c * Xr))
    rep = solution["objective_value"]
    if isinstance(rep, (bool, np.bool_)) or not isinstance(rep, (numbers.Real, np.integer, np.floating)):
        rep_arr = _real_array(rep)
        if rep_arr is None or rep_arr.size != 1:
            return False
        rep = rep_arr.reshape(())
    rep = float(rep)
    if not np.isfinite(rep) or abs(rep - obj) > OBJ_REPORT_RTOL * max(1.0, abs(obj)):
        return False

    best = _best_objective(f, s, d, c)
    if best is None:
        return False
    return bool(obj <= best + OPT_RTOL * abs(best) + 1e-9)


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
