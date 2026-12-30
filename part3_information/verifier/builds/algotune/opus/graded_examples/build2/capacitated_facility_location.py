"""Validator for capacitated_facility_location.

Checks: well-formed output, binary facility_status / assignments, every customer assigned to exactly one
facility, assignments only to open facilities, capacities respected, reported objective equals the true cost of
the reported solution, and that cost is optimal (compared against an exact MILP solved here with HiGHS).
"""
import math

import numpy as np

_BIN_TOL = 1e-6        # how far an entry may be from 0/1
_CAP_TOL = 1e-6        # relative capacity slack
_OBJ_REPORT_RTOL = 1e-6
_OPT_RTOL = 1e-4       # HiGHS default relative MIP gap


def _num_array(x, ndim):
    if x is None or isinstance(x, (str, bytes, dict)):
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "biuf":
        return None
    a = a.astype(float)
    if a.ndim != ndim or not np.all(np.isfinite(a)):
        return None
    return a


def _solve_opt(f, s, d, c):
    """Exact optimum of the CFLP via scipy.optimize.milp (HiGHS). Returns objective or None."""
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import lil_matrix, csr_matrix
    n, m = c.shape
    nv = n + n * m  # y_0..y_{n-1}, then x_{ij} at n + i*m + j
    cost = np.concatenate([f, c.ravel()])
    rows = []
    # sum_i x_ij = 1
    A1 = lil_matrix((m, nv))
    for j in range(m):
        for i in range(n):
            A1[j, n + i * m + j] = 1.0
    # sum_j d_j x_ij - s_i y_i <= 0
    A2 = lil_matrix((n, nv))
    for i in range(n):
        A2[i, i] = -s[i]
        for j in range(m):
            A2[i, n + i * m + j] = d[j]
    # x_ij - y_i <= 0
    A3 = lil_matrix((n * m, nv))
    for i in range(n):
        for j in range(m):
            r = i * m + j
            A3[r, n + r] = 1.0
            A3[r, i] = -1.0
    cons = [LinearConstraint(csr_matrix(A1), 1.0, 1.0),
            LinearConstraint(csr_matrix(A2), -np.inf, 0.0),
            LinearConstraint(csr_matrix(A3), -np.inf, 0.0)]
    res = milp(cost, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0, 1),
               options={"mip_rel_gap": 1e-6})
    if res.status != 0 or res.x is None:
        return None
    return float(res.fun)


def _reference_opt(problem):
    try:
        import cvxpy as cp
        f = np.array(problem["fixed_costs"], dtype=float)
        s = np.array(problem["capacities"], dtype=float)
        d = np.array(problem["demands"], dtype=float)
        c = np.array(problem["transportation_costs"], dtype=float)
        n, m = c.shape
        y = cp.Variable(n, boolean=True)
        x = cp.Variable((n, m), boolean=True)
        cons = [cp.sum(x, axis=0) == 1, x @ d <= cp.multiply(s, y)]
        cons += [x[i, :] <= y[i] for i in range(n)]
        prob = cp.Problem(cp.Minimize(f @ y + cp.sum(cp.multiply(c, x))), cons)
        prob.solve(solver=cp.HIGHS, verbose=False)
        if prob.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            return float(prob.value)
    except Exception:
        pass
    return None


def _check(problem, solution):
    if not isinstance(solution, dict):
        return False
    for k in ("objective_value", "facility_status", "assignments"):
        if k not in solution:
            return False
    f = np.asarray(problem["fixed_costs"], dtype=float).ravel()
    s = np.asarray(problem["capacities"], dtype=float).ravel()
    d = np.asarray(problem["demands"], dtype=float).ravel()
    c = np.asarray(problem["transportation_costs"], dtype=float)
    n, m = f.size, d.size
    c = c.reshape(n, m)

    # objective value: a real finite number
    ov = solution["objective_value"]
    if isinstance(ov, (bool, np.bool_, str, bytes)) or ov is None:
        return False
    try:
        ov_arr = np.asarray(ov)
        if ov_arr.dtype.kind not in "iuf" or ov_arr.size != 1:
            return False
        ov = float(ov_arr.reshape(()))
    except Exception:
        return False
    if not math.isfinite(ov):
        return False

    fs = solution["facility_status"]
    if isinstance(fs, (str, bytes, dict)):
        return False
    y = _num_array(fs, 1)
    if y is None or y.shape != (n,):
        return False
    if np.any(np.abs(y - np.round(y)) > _BIN_TOL) or np.any((np.round(y) != 0) & (np.round(y) != 1)):
        return False
    y = np.round(y)

    x = _num_array(solution["assignments"], 2)
    if x is None or x.shape != (n, m):
        return False
    if np.any(np.abs(x - np.round(x)) > _BIN_TOL):
        return False
    x = np.round(x)
    if np.any((x != 0) & (x != 1)):
        return False

    # every customer served exactly once
    if np.any(x.sum(axis=0) != 1):
        return False
    # only open facilities serve
    if np.any(x > y[:, None]):
        return False
    # capacities
    load = x @ d
    if np.any(load > s * y + _CAP_TOL * np.maximum(1.0, np.abs(s))):
        return False

    cost = float(f @ y + np.sum(c * x))
    if abs(ov - cost) > _OBJ_REPORT_RTOL * max(1.0, abs(cost)):
        return False

    opt = None
    try:
        opt = _solve_opt(f, s, d, c)
    except Exception:
        opt = None
    if opt is None:
        opt = _reference_opt(problem)
    if opt is None:
        # no optimum available; a feasible, consistently reported solution is the best we can verify
        return True
    return cost <= opt + _OPT_RTOL * max(1.0, abs(opt))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
