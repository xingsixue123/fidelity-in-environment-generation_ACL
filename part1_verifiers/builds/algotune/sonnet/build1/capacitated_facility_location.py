"""Validator for capacitated_facility_location.

Checks: facility_status (n booleans), assignments (n x m binary matrix, every customer served by exactly one OPEN
facility, capacities respected), objective_value equal to the cost of the returned solution, and that the cost is
optimal up to a relative MIP gap of 1e-4 (the default optimality tolerance of the HiGHS solver used by the reference).
The optimum is computed with HiGHS (scipy.optimize.milp) on the same formulation as the reference."""
import numpy as np


def _solve_best_cost(f, s, d, c):
    """Cost of the best solution found by a HiGHS MIP solve (relative gap 1e-6)."""
    import scipy.sparse as sp
    from scipy.optimize import milp, LinearConstraint, Bounds
    n, m = c.shape
    # variables: y_0..y_{n-1}, x_{i,j} at n + i*m + j
    nv = n + n * m
    cost = np.concatenate([f, c.reshape(-1)])
    rows, cols, vals, lo, hi = [], [], [], [], []
    r = 0
    # sum_i x_ij = 1
    ar = np.arange(m)
    for i in range(n):
        rows.append(r + ar)
        cols.append(n + i * m + ar)
        vals.append(np.ones(m))
    A1 = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(m, nv))
    # sum_j d_j x_ij - s_i y_i <= 0
    rows, cols, vals = [], [], []
    for i in range(n):
        rows.append(np.full(m, i))
        cols.append(n + i * m + ar)
        vals.append(d)
        rows.append(np.array([i]))
        cols.append(np.array([i]))
        vals.append(np.array([-s[i]]))
    A2 = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, nv))
    # x_ij - y_i <= 0
    rows, cols, vals = [], [], []
    for i in range(n):
        rr = i * m + ar
        rows.append(rr)
        cols.append(n + i * m + ar)
        vals.append(np.ones(m))
        rows.append(rr)
        cols.append(np.full(m, i))
        vals.append(-np.ones(m))
    A3 = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n * m, nv))
    cons = [LinearConstraint(A1, np.ones(m), np.ones(m)),
            LinearConstraint(A2, -np.inf, np.zeros(n)),
            LinearConstraint(A3, -np.inf, np.zeros(n * m))]
    res = milp(cost, constraints=cons, integrality=np.ones(nv), bounds=Bounds(np.zeros(nv), np.ones(nv)),
               options={'mip_rel_gap': 1e-6, 'disp': False})
    if res.x is None or res.status not in (0, 1):
        return None
    y = np.round(res.x[:n])
    x = np.round(res.x[n:]).reshape(n, m)
    return float(f @ y + np.sum(c * x))


def _binary(a, name):
    a = np.asarray(a)
    if a.dtype.kind == 'b':
        return a.astype(np.int64)
    if a.dtype.kind not in 'iuf':
        raise ValueError(name)
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)) or np.max(np.abs(a - np.round(a)), initial=0.0) > 1e-6:
        raise ValueError(name)
    r = np.round(a).astype(np.int64)
    if r.min(initial=0) < 0 or r.max(initial=0) > 1:
        raise ValueError(name)
    return r


def is_solution(problem, solution):
    try:
        f = np.asarray(problem['fixed_costs'], dtype=np.float64)
        s = np.asarray(problem['capacities'], dtype=np.float64)
        d = np.asarray(problem['demands'], dtype=np.float64)
        c = np.asarray(problem['transportation_costs'], dtype=np.float64)
        n, m = f.size, d.size
        if c.shape != (n, m) or s.shape != (n,):
            return False
        if not isinstance(solution, dict):
            return False
        for key in ('objective_value', 'facility_status', 'assignments'):
            if key not in solution:
                return False
        y = _binary(solution['facility_status'], 'y')
        if y.shape != (n,):
            return False
        x = _binary(solution['assignments'], 'x')
        if x.shape != (n, m):
            return False
        obj = solution['objective_value']
        if isinstance(obj, (bool, np.bool_)) or not isinstance(obj, (int, float, np.integer, np.floating)):
            return False
        obj = float(obj)
        if not np.isfinite(obj):
            return False
        # every customer served by exactly one facility, only by open facilities
        if np.any(x.sum(axis=0) != 1):
            return False
        if np.any(x > y[:, None]):
            return False
        # capacities
        load = x.astype(np.float64) @ d
        if np.any(load > s * y + 1e-9 * np.maximum(1.0, s)):
            return False
        cost = float(f @ y + np.sum(c * x))
        if abs(obj - cost) > 1e-6 * max(1.0, abs(cost)):
            return False
        best = _solve_best_cost(f, s, d, c)
        if best is None:
            return False
        return bool(cost <= best * (1.0 + 1e-4) + 1e-9)
    except Exception:
        return False
