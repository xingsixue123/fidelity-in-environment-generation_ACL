"""Validator for the capacitated_facility_location task.

Feasibility of the submitted (facility_status y, assignments x):
  * y: n booleans (or 0/1 numbers); x: n x m with entries 0/1 (within 1e-6);
  * every customer assigned to exactly one facility, only to open facilities (x_ij <= y_i);
  * capacities: sum_j d_j x_ij <= s_i y_i  (relative slack 1e-9).
Optimality: the cost  sum_i f_i y_i + sum_ij c_ij x_ij  must be <= OPT_ub * (1 + 1e-4), where OPT_ub is the
objective of the MIP solved by HiGHS (scipy.optimize.milp) with its default 1e-4 relative gap - the same solver
and gap as the reference (cvxpy + HiGHS), so any answer at least as good as a gap-1e-4 HiGHS solution passes.
The reported objective_value must equal the cost of the submitted assignment within 1e-6 relative.
"""
import numbers

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix

_INT_TOL = 1e-6
_CAP_RTOL = 1e-9
_OPT_RTOL = 1e-4
_OBJ_RTOL = 1e-6


def _as_real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "biuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def _solve_mip(f, s, d, c):
    """Optimal (gap 1e-4) objective of the CFLP, via HiGHS."""
    n, m = c.shape
    nv = n + n * m
    cost = np.concatenate([f, c.ravel()])
    rows, cols, vals = [], [], []
    # sum_i x_ij = 1
    ii, jj = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    rows.append(jj.ravel()); cols.append((n + ii * m + jj).ravel()); vals.append(np.ones(n * m))
    # sum_j d_j x_ij - s_i y_i <= 0
    rows.append(m + np.arange(n)); cols.append(np.arange(n)); vals.append(-s)
    rows.append((m + ii).ravel()); cols.append((n + ii * m + jj).ravel()); vals.append(np.tile(d, n))
    # x_ij - y_i <= 0
    r3 = (m + n + ii * m + jj).ravel()
    rows.append(r3); cols.append(ii.ravel()); vals.append(-np.ones(n * m))
    rows.append(r3); cols.append((n + ii * m + jj).ravel()); vals.append(np.ones(n * m))
    nc = m + n + n * m
    A = csc_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(nc, nv))
    lo = np.full(nc, -np.inf)
    hi = np.zeros(nc)
    lo[:m] = 1.0
    hi[:m] = 1.0
    res = milp(cost, constraints=LinearConstraint(A, lo, hi), integrality=np.ones(nv),
               bounds=Bounds(0, 1))
    if res.x is None or not np.isfinite(res.fun):
        return None
    return float(res.fun)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    f = np.asarray(problem["fixed_costs"], dtype=np.float64)
    s = np.asarray(problem["capacities"], dtype=np.float64)
    d = np.asarray(problem["demands"], dtype=np.float64)
    c = np.asarray(problem["transportation_costs"], dtype=np.float64)
    n, m = f.size, d.size
    if c.shape != (n, m) or s.shape != (n,):
        return False
    if not isinstance(solution, dict):
        return False
    if not all(key in solution for key in ("objective_value", "facility_status", "assignments")):
        return False
    y = _as_real_array(solution["facility_status"])
    x = _as_real_array(solution["assignments"])
    if y is None or x is None or y.shape != (n,) or x.shape != (n, m):
        return False
    ov = solution["objective_value"]
    if isinstance(ov, (bool, np.bool_)) or not isinstance(ov, numbers.Real) or not np.isfinite(float(ov)):
        return False
    ov = float(ov)

    # binary
    if np.any(np.abs(y - np.round(y)) > _INT_TOL) or np.any(np.abs(x - np.round(x)) > _INT_TOL):
        return False
    y = np.round(y)
    x = np.round(x)
    if np.any((y != 0) & (y != 1)) or np.any((x != 0) & (x != 1)):
        return False
    # each customer served exactly once, only by open facilities
    if not np.all(x.sum(axis=0) == 1):
        return False
    if np.any(x > y[:, None]):
        return False
    # capacities
    load = x @ d
    if np.any(load > s * y * (1 + _CAP_RTOL) + 1e-9):
        return False

    cost = float(f @ y + np.sum(c * x))
    if abs(ov - cost) > _OBJ_RTOL * max(1.0, abs(cost)):
        return False
    opt = _solve_mip(f, s, d, c)
    if opt is None:
        return False
    return bool(cost <= opt * (1 + _OPT_RTOL) + 1e-9)
