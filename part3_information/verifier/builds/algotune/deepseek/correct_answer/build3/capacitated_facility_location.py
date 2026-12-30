import numpy as np


def _as_float_matrix(x):
    a = np.asarray(x, dtype=float)
    if a.ndim != 2 or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _optimal_objective(fixed, cap, dem, tc):
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import coo_matrix
    n = fixed.size
    m = dem.size
    nv = n + n * m
    c = np.empty(nv, dtype=float)
    c[:n] = fixed
    c[n:] = tc.ravel()
    integrality = np.ones(nv, dtype=int)
    bounds = Bounds(lb=0.0, ub=1.0)
    ncon = m + n + n * m
    # Type 1: sum_i x_ij = 1
    jj, ii = np.meshgrid(np.arange(m), np.arange(n))
    r1 = jj.ravel()
    c1 = (n + ii * m + jj).ravel()
    v1 = np.ones(n * m)
    # Type 2: sum_j d_j x_ij - cap_i y_i <= 0
    r2y = m + np.arange(n)
    c2y = np.arange(n)
    v2y = -cap
    ii2, jj2 = np.meshgrid(np.arange(n), np.arange(m), indexing='ij')
    r2x = (m + ii2).ravel()
    c2x = (n + ii2 * m + jj2).ravel()
    v2x = np.tile(dem, n)
    # Type 3: x_ij - y_i <= 0
    base = (m + n + ii2 * m + jj2).ravel()
    r3y = base
    c3y = ii2.ravel()
    v3y = -np.ones(n * m)
    r3x = base
    c3x = (n + ii2 * m + jj2).ravel()
    v3x = np.ones(n * m)
    rows = np.concatenate([r1, r2y, r2x, r3y, r3x])
    cols = np.concatenate([c1, c2y, c2x, c3y, c3x])
    vals = np.concatenate([v1, v2y, v2x, v3y, v3x])
    A = coo_matrix((vals, (rows, cols)), shape=(ncon, nv)).tocsc()
    lower = np.full(ncon, -np.inf)
    upper = np.full(ncon, np.inf)
    lower[:m] = 1.0
    upper[:m] = 1.0
    upper[m:] = 0.0
    res = milp(c, constraints=LinearConstraint(A, lower, upper),
               integrality=integrality, bounds=bounds)
    if not res.success or res.fun is None or not np.isfinite(res.fun):
        raise ValueError
    return float(res.fun)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        fixed = np.asarray(problem['fixed_costs'], dtype=float)
        cap = np.asarray(problem['capacities'], dtype=float)
        dem = np.asarray(problem['demands'], dtype=float)
        tc = _as_float_matrix(problem['transportation_costs'])
        n = fixed.size
        m = dem.size
        if n == 0 or m == 0 or fixed.ndim != 1 or cap.shape != (n,) or dem.ndim != 1 or tc.shape != (n, m):
            return False
        if not (np.all(np.isfinite(fixed)) and np.all(np.isfinite(cap)) and np.all(np.isfinite(dem))):
            return False

        y = np.asarray(solution['facility_status'])
        x = np.asarray(solution['assignments'], dtype=float)
        if x.shape != (n, m) or not np.all(np.isfinite(x)):
            return False
        if y.ndim != 1 or y.size != n:
            return False
        yf = y.astype(float)
        if not np.all(np.isfinite(yf)):
            return False
        # y must be binary and x must be binary
        if np.max(np.abs(yf - np.round(yf))) > 1e-6:
            return False
        if np.max(np.abs(x - np.round(x))) > 1e-6:
            return False
        yb = np.round(yf).astype(bool)
        xb = np.round(x).astype(bool)
        # Each customer exactly once; only open facilities may serve; capacities respected.
        if not np.all(xb.sum(axis=0) == 1):
            return False
        if np.any(xb & (~yb)[:, None]):
            return False
        load = dem @ xb.T
        if np.any(load > cap * yb + 1e-7 * (1.0 + np.abs(cap * yb))):
            return False

        obj = float(fixed @ yb + np.sum(tc * xb))
        reported = float(solution['objective_value'])
        if not np.isfinite(reported):
            return False
        if abs(reported - obj) > 1e-5 * (1.0 + abs(obj)):
            return False
        opt = _optimal_objective(fixed, cap, dem, tc)
        if obj > opt + 1e-5 * (1.0 + abs(opt)):
            return False
        return True
    except Exception:
        return False
