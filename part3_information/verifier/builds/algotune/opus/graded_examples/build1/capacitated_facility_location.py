"""Validator for capacitated_facility_location.

A solution is accepted iff it is a feasible *binary* assignment (y in {0,1}^n, x in {0,1}^{n x m},
every customer served by exactly one open facility, capacities respected), its reported objective
equals the objective recomputed from (y, x), and that objective is optimal (compared with an
optimum computed here with HiGHS through scipy.optimize.milp, gap 0).
"""
import math
from numbers import Real

import numpy as np

_INT_TOL = 1e-5       # how far a "binary" entry may be from 0 / 1
_CAP_TOL = 1e-6       # relative slack on the capacity constraints
_OBJ_REPORT_RTOL = 1e-5
_OPT_RTOL = 1e-6


def _is_real(v):
    return isinstance(v, (Real, np.integer, np.floating)) and not isinstance(v, (str, bytes))


def _numeric_array(obj):
    try:
        if isinstance(obj, (str, bytes, dict)) or obj is None:
            return None
        arr = np.asarray(obj)
    except Exception:
        return None
    if arr.dtype.kind not in "biuf":
        return None
    return arr.astype(float)


def _optimal_value(f, s, d, c):
    """Exact optimum of the CFLP (binary x and y) with HiGHS; returns (value, proven)."""
    from scipy.optimize import milp, LinearConstraint, Bounds
    import scipy.sparse as sp

    n, m = c.shape
    nv = n + n * m
    cost = np.concatenate([f, c.ravel()])
    # x index of (i, j): n + i*m + j
    rows, cols, vals = [], [], []
    r = 0
    # sum_i x_ij = 1
    for j in range(m):
        for i in range(n):
            rows.append(r); cols.append(n + i * m + j); vals.append(1.0)
        r += 1
    n_assign = r
    # sum_j d_j x_ij - s_i y_i <= 0
    for i in range(n):
        for j in range(m):
            rows.append(r); cols.append(n + i * m + j); vals.append(d[j])
        rows.append(r); cols.append(i); vals.append(-s[i])
        r += 1
    # x_ij - y_i <= 0
    for i in range(n):
        for j in range(m):
            rows.append(r); cols.append(n + i * m + j); vals.append(1.0)
            rows.append(r); cols.append(i); vals.append(-1.0)
            r += 1
    A = sp.csr_matrix((vals, (rows, cols)), shape=(r, nv))
    lb = np.full(r, -np.inf)
    ub = np.zeros(r)
    lb[:n_assign] = 1.0
    ub[:n_assign] = 1.0
    res = milp(cost, integrality=np.ones(nv), bounds=Bounds(0, 1),
               constraints=LinearConstraint(A, lb, ub),
               options={"mip_rel_gap": 0.0, "time_limit": 120.0, "disp": False})
    if res.x is None or res.fun is None:
        return None, False
    return float(res.fun), bool(res.status == 0)


def is_solution(problem, solution) -> bool:
    try:
        f = np.asarray(problem["fixed_costs"], dtype=float).ravel()
        s = np.asarray(problem["capacities"], dtype=float).ravel()
        d = np.asarray(problem["demands"], dtype=float).ravel()
        c = np.asarray(problem["transportation_costs"], dtype=float)
        n, m = f.size, d.size
        c = c.reshape(n, m)

        if not isinstance(solution, dict):
            return False
        for key in ("objective_value", "facility_status", "assignments"):
            if key not in solution:
                return False

        rep = solution["objective_value"]
        if isinstance(rep, (bool, np.bool_)) or not _is_real(rep):
            return False
        rep = float(rep)
        if not math.isfinite(rep):
            return False

        fs = solution["facility_status"]
        if isinstance(fs, (str, bytes, dict)) or fs is None:
            return False
        try:
            fs_list = list(fs)
        except Exception:
            return False
        if len(fs_list) != n:
            return False
        y = np.empty(n)
        for i, v in enumerate(fs_list):
            if isinstance(v, (bool, np.bool_)):
                y[i] = 1.0 if bool(v) else 0.0
            elif _is_real(v):
                fv = float(v)
                if not math.isfinite(fv):
                    return False
                if abs(fv) <= _INT_TOL:
                    y[i] = 0.0
                elif abs(fv - 1.0) <= _INT_TOL:
                    y[i] = 1.0
                else:
                    return False
            else:
                return False

        x = _numeric_array(solution["assignments"])
        if x is None or x.shape != (n, m) or not np.all(np.isfinite(x)):
            return False
        xr = np.round(x)
        if np.any(np.abs(x - xr) > _INT_TOL) or np.any((xr != 0.0) & (xr != 1.0)):
            return False
        x = xr

        # each customer served by exactly one facility
        if np.any(x.sum(axis=0) != 1.0):
            return False
        # only open facilities serve customers
        if np.any(x > y[:, None]):
            return False
        # capacities
        load = x @ d
        if np.any(load > s * y + _CAP_TOL * np.maximum(1.0, np.abs(s))):
            return False

        obj = float(f @ y + np.sum(c * x))
        if abs(rep - obj) > _OBJ_REPORT_RTOL * max(1.0, abs(obj)):
            return False

        opt, _proven = _optimal_value(f, s, d, c)
        if opt is None or not math.isfinite(opt):
            return False
        return bool(obj <= opt + _OPT_RTOL * max(1.0, abs(opt)))
    except Exception:
        return False
