"""Validator for capacitated_facility_location.

Checks structure, feasibility of the returned assignment, consistency of the reported objective with the
assignment, and optimality (within the MIP gap of the reference solver) against an independently solved MIP.
"""
import numbers

import numpy as np

_REL_TOL_OPT = 1e-4      # allowed relative sub-optimality (HiGHS default MIP gap is 1e-4)
_ABS_TOL_OPT = 1e-6


def _to_float_array(x, ndim):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError("bad array")
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USV":
        raise ValueError("bad dtype")
    a = a.astype(float)
    if a.ndim != ndim or not np.all(np.isfinite(a)):
        raise ValueError("bad shape / non-finite")
    return a


def _bool_vec(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USV":
        raise ValueError
    if a.shape != (n,):
        raise ValueError
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        raise ValueError
    if not np.all((a == 0) | (a == 1)):
        raise ValueError
    return a


def _solve_reference(f, s, d, c):
    import scipy.sparse as sp
    from scipy.optimize import milp, LinearConstraint, Bounds
    n, m = c.shape
    nv = n + n * m
    cost = np.concatenate([f, c.ravel()])
    A1 = sp.hstack([sp.csr_matrix((m, n)), sp.hstack([sp.identity(m, format="csr")] * n)]).tocsr()
    A2 = sp.hstack([-sp.diags(s), sp.kron(sp.identity(n), sp.csr_matrix(d[None, :]))]).tocsr()
    A3 = sp.hstack([-sp.kron(sp.identity(n), sp.csr_matrix(np.ones((m, 1)))), sp.identity(n * m)]).tocsr()
    A4 = sp.csr_matrix(np.concatenate([s, np.zeros(n * m)])[None, :])  # valid inequality: total capacity >= demand
    cons = [LinearConstraint(A1, 1, 1), LinearConstraint(A2, -np.inf, 0),
            LinearConstraint(A3, -np.inf, 0), LinearConstraint(A4, d.sum(), np.inf)]
    r = milp(cost, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0, 1),
             options={"mip_rel_gap": 1e-4, "disp": False})
    if r.x is None or r.status != 0:
        return None
    return float(r.fun)


def _check(problem, solution):
    f = _to_float_array(problem["fixed_costs"], 1)
    s = _to_float_array(problem["capacities"], 1)
    d = _to_float_array(problem["demands"], 1)
    c = _to_float_array(problem["transportation_costs"], 2)
    n, m = c.shape
    if f.shape != (n,) or s.shape != (n,) or d.shape != (m,):
        return False

    if not isinstance(solution, dict):
        return False
    for key in ("objective_value", "facility_status", "assignments"):
        if key not in solution:
            return False

    obj = solution["objective_value"]
    if isinstance(obj, (bool, np.bool_)) or not isinstance(obj, (numbers.Real, np.ndarray)):
        return False
    obj = float(np.asarray(obj, dtype=float).reshape(()))
    if not np.isfinite(obj):
        return False

    y = _bool_vec(solution["facility_status"], n)
    x = _to_float_array(solution["assignments"], 2)
    if x.shape != (n, m):
        return False
    # binary assignment variables (tolerate tiny numerical noise only)
    xr = np.round(x)
    if np.max(np.abs(x - xr)) > 1e-6 or xr.min() < 0 or xr.max() > 1:
        return False
    x = xr

    # every customer is served by exactly one facility
    if not np.all(x.sum(axis=0) == 1):
        return False
    # x_ij <= y_i
    if np.any(x > y[:, None]):
        return False
    # capacity
    load = x @ d
    if np.any(load > s * y * (1 + 1e-9) + 1e-9 * max(1.0, float(s.max()))):
        return False

    cost = float(f @ y + np.sum(c * x))
    if abs(cost - obj) > 1e-6 * max(1.0, abs(cost)):
        return False

    ref = _solve_reference(f, s, d, c)
    if ref is None:
        return False
    return cost <= ref * (1 + _REL_TOL_OPT) + _ABS_TOL_OPT


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
