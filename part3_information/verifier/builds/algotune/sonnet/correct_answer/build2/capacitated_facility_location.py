import numpy as np


def _bool_vec(x, n):
    if x is None or isinstance(x, (str, bytes, dict)):
        return None
    a = np.asarray(x)
    if a.shape != (n,):
        return None
    if a.dtype.kind == "b":
        return a.astype(bool)
    if a.dtype.kind in "iuf":
        a = a.astype(np.float64)
        if not np.all(np.isfinite(a)) or np.any(np.abs(a - np.round(a)) > 1e-9) or np.any((np.round(a) < 0) | (np.round(a) > 1)):
            return None
        return np.round(a).astype(bool)
    return None


def _optimum(f, s, dem, c):
    """Optimal CFLP value (and a solution) with HiGHS via scipy.optimize.milp."""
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
        for j in range(m):
            rows.append(r); cols.append(n + i * m + j); vals.append(dem[j])
        rows.append(r); cols.append(i); vals.append(-s[i])
        lo.append(-np.inf); hi.append(0.0); r += 1
    # x_ij - y_i <= 0
    for i in range(n):
        for j in range(m):
            rows.append(r); cols.append(n + i * m + j); vals.append(1.0)
            rows.append(r); cols.append(i); vals.append(-1.0)
            lo.append(-np.inf); hi.append(0.0); r += 1
    A = coo_matrix((vals, (rows, cols)), shape=(r, nv)).tocsc()
    res = milp(cost, constraints=LinearConstraint(A, np.array(lo), np.array(hi)),
               integrality=np.ones(nv), bounds=Bounds(0, 1))
    if res.x is None or not res.success:
        return None
    return float(res.fun)


def is_solution(problem, solution) -> bool:
    try:
        f = np.asarray(problem["fixed_costs"], dtype=np.float64)
        s = np.asarray(problem["capacities"], dtype=np.float64)
        dem = np.asarray(problem["demands"], dtype=np.float64)
        c = np.asarray(problem["transportation_costs"], dtype=np.float64)
        n, m = f.size, dem.size
        if c.shape != (n, m) or s.shape != (n,):
            return False
        if not isinstance(solution, dict) or not all(k in solution for k in ("objective_value", "facility_status", "assignments")):
            return False
        y = _bool_vec(solution["facility_status"], n)
        if y is None:
            return False
        xa = solution["assignments"]
        if xa is None or isinstance(xa, (str, bytes, dict)):
            return False
        x = np.asarray(xa)
        if x.dtype.kind not in "biuf":
            return False
        x = x.astype(np.float64)
        if x.shape != (n, m) or not np.all(np.isfinite(x)):
            return False
        # binary assignment variables
        if np.any(np.abs(x - np.round(x)) > 1e-6) or np.any(x < -1e-6) or np.any(x > 1 + 1e-6):
            return False
        x = np.round(x)
        ov = solution["objective_value"]
        if ov is None or isinstance(ov, (str, bytes, dict, bool)):
            return False
        ov = float(np.asarray(ov, dtype=np.float64).ravel()[0]) if np.size(ov) == 1 else None
        if ov is None or not np.isfinite(ov):
            return False
        # every customer served by exactly one facility
        if np.any(x.sum(axis=0) != 1):
            return False
        # x_ij <= y_i
        if np.any(x > y[:, None].astype(np.float64)):
            return False
        # capacity
        load = x @ dem
        if np.any(load > s * y + 1e-6 * np.maximum(1.0, s)):
            return False
        total = float(f @ y.astype(np.float64) + np.sum(c * x))
        if abs(total - ov) > 1e-6 * max(1.0, abs(total)):
            return False
        opt = _optimum(f, s, dem, c)
        if opt is None:
            return False
        # MIP solvers stop at a relative gap (HiGHS default 1e-4), so both the reference value `opt` and a
        # solver's answer may be up to ~1e-4 above the true optimum: accept anything within 2e-4 of `opt`.
        return bool(total <= opt * (1.0 + 2e-4) + 1e-6)
    except Exception:
        return False
