"""Validator for capacitated_facility_location.

facility_status: n booleans (0/1 accepted); assignments: n x m matrix of 0/1 (within 1e-6); every customer is served by
exactly one facility, only by an open one, and no facility exceeds its capacity (tolerance 1e-7 relative); the
objective recomputed from the answer (fixed costs of the open facilities + transportation costs) must match the reported
objective_value (1e-6 relative) and be near-optimal: <= (1 + 2e-4) * (HiGHS dual bound on the optimum, solved to a
relative MIP gap of 1e-5).  The 2e-4 slack covers the default MIP gap (1e-4) of the solvers the reference
implementations use, so that their (provably near-optimal) answers are accepted."""
import hashlib
import numpy as np

_CACHE = {}


def _real_array(x):
    try:
        a = np.asarray(x)
        if a.dtype.kind in 'US':
            return None
        if a.dtype.kind == 'O':
            a = np.array(x, dtype=np.float64)
        if a.dtype.kind == 'c':
            if np.any(a.imag != 0):
                return None
            a = a.real
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)):
            return None
        return a
    except Exception:
        return None


def _optimal_value(f, s, d, c):
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import coo_matrix
    n, m = c.shape
    nv = n + n * m
    cost = np.concatenate([f, c.ravel()])
    rows, cols, vals = [], [], []
    r = 0
    lo, hi = [], []
    # sum_i x_ij = 1
    for j in range(m):
        for i in range(n):
            rows.append(r); cols.append(n + i * m + j); vals.append(1.0)
        lo.append(1.0); hi.append(1.0); r += 1
    # sum_j d_j x_ij - s_i y_i <= 0
    for i in range(n):
        rows.append(r); cols.append(i); vals.append(-s[i])
        for j in range(m):
            rows.append(r); cols.append(n + i * m + j); vals.append(d[j])
        lo.append(-np.inf); hi.append(0.0); r += 1
    # x_ij - y_i <= 0
    for i in range(n):
        for j in range(m):
            rows.append(r); cols.append(n + i * m + j); vals.append(1.0)
            rows.append(r); cols.append(i); vals.append(-1.0)
            lo.append(-np.inf); hi.append(0.0); r += 1
    A = coo_matrix((vals, (rows, cols)), shape=(r, nv)).tocsc()
    res = milp(cost, constraints=LinearConstraint(A, np.array(lo), np.array(hi)), integrality=np.ones(nv),
               bounds=Bounds(0, 1), options={'mip_rel_gap': 1e-5})
    if res.x is None or res.status not in (0, 1):
        return None
    lb = getattr(res, 'mip_dual_bound', None)
    if lb is None or not np.isfinite(lb):
        return float(res.fun)
    return float(min(lb, res.fun))


def is_solution(problem, solution) -> bool:
    try:
        f = _real_array(problem['fixed_costs'])
        s = _real_array(problem['capacities'])
        d = _real_array(problem['demands'])
        c = _real_array(problem['transportation_costs'])
        if f is None or s is None or d is None or c is None:
            return False
        n, m = f.shape[0], d.shape[0]
        if f.ndim != 1 or s.shape != (n,) or d.ndim != 1 or c.shape != (n, m):
            return False
        if not isinstance(solution, dict) or not all(k in solution for k in ('objective_value', 'facility_status', 'assignments')):
            return False
        ov = np.asarray(solution['objective_value'])
        if ov.dtype.kind not in 'iuf' or ov.size != 1:
            return False
        ov = float(ov.reshape(-1)[0])
        if not np.isfinite(ov):
            return False
        ys = np.asarray(solution['facility_status'])
        if ys.dtype.kind == 'O':
            try:
                ys = np.array(solution['facility_status'], dtype=np.float64)
            except Exception:
                return False
        if ys.dtype.kind not in 'biuf' or ys.shape != (n,):
            return False
        y = ys.astype(np.float64)
        if np.any(np.abs(y - np.round(y)) > 1e-6) or np.any(np.round(y) < 0) or np.any(np.round(y) > 1):
            return False
        y = np.round(y)
        x = _real_array(solution['assignments'])
        if x is None or x.shape != (n, m):
            return False
        if np.any(np.abs(x - np.round(x)) > 1e-6):
            return False
        x = np.round(x)
        if np.any(x < 0) or np.any(x > 1):
            return False
        # every customer exactly once
        if np.any(x.sum(axis=0) != 1):
            return False
        # only open facilities serve
        if np.any(x > y[:, None]):
            return False
        # capacities
        load = x @ d
        if np.any(load > s * y * (1 + 1e-7) + 1e-7):
            return False
        total = float(f @ y + np.sum(c * x))
        if abs(ov - total) > 1e-6 * max(1.0, abs(total)):
            return False
        key = hashlib.sha1(f.tobytes() + s.tobytes() + d.tobytes() + c.tobytes()).hexdigest()
        if key not in _CACHE:
            if len(_CACHE) > 64:
                _CACHE.clear()
            _CACHE[key] = _optimal_value(f, s, d, c)
        opt = _CACHE[key]
        if opt is None:
            return False
        return bool(total <= opt * (1 + 2e-4) + 1e-9)
    except Exception:
        return False
