"""Validator for the Capacitated Facility Location task."""
import numpy as np


def _real_scalar(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, np.ndarray):
        if v.ndim != 0:
            return None
        v = v[()]
    if isinstance(v, (int, float, np.integer, np.floating)):
        v = float(v)
        return v if np.isfinite(v) else None
    return None


def _optimal_value(f, s, d, c):
    """Exact optimum of the MIP (HiGHS via scipy, zero relative gap)."""
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import coo_matrix
    n, m = c.shape
    nv = n + n * m
    cost = np.concatenate([f, c.ravel()])
    ii, jj = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    xidx = (n + ii * m + jj).ravel()          # column index of x_ij
    # (1) sum_i x_ij = 1
    r1 = np.tile(np.arange(m), n)
    c1 = xidx
    v1 = np.ones(n * m)
    # (2) sum_j d_j x_ij - s_i y_i <= 0
    r2 = m + ii.ravel()
    c2 = xidx
    v2 = np.tile(d, n)
    r2b = m + np.arange(n)
    c2b = np.arange(n)
    v2b = -s
    # (3) x_ij - y_i <= 0
    r3 = m + n + np.arange(n * m)
    r3b = r3
    c3b = np.repeat(np.arange(n), m)
    rows = np.concatenate([r1, r2, r2b, r3, r3b])
    cols = np.concatenate([c1, c2, c2b, xidx, c3b])
    vals = np.concatenate([v1, v2, v2b, np.ones(n * m), -np.ones(n * m)])
    A = coo_matrix((vals, (rows, cols)), shape=(m + n + n * m, nv)).tocsr()
    lo = np.concatenate([np.ones(m), np.full(n + n * m, -np.inf)])
    hi = np.concatenate([np.ones(m), np.zeros(n + n * m)])
    res = milp(cost, constraints=LinearConstraint(A, lo, hi), integrality=np.ones(nv),
               bounds=Bounds(0, 1), options={"mip_rel_gap": 0.0})
    if res.status != 0 or res.fun is None or not np.isfinite(res.fun):
        return None
    return float(res.fun)


def is_solution(problem, solution) -> bool:
    try:
        f = np.asarray(problem["fixed_costs"], dtype=float).ravel()
        s = np.asarray(problem["capacities"], dtype=float).ravel()
        d = np.asarray(problem["demands"], dtype=float).ravel()
        c = np.asarray(problem["transportation_costs"], dtype=float)
        n, m = f.size, d.size
        if c.shape != (n, m) or s.size != n:
            return False

        if not hasattr(solution, "keys"):
            return False
        for key in ("objective_value", "facility_status", "assignments"):
            if key not in solution:
                return False

        claimed = _real_scalar(solution["objective_value"])
        if claimed is None:
            return False

        # facility_status: n booleans (0/1 numbers tolerated)
        fs = solution["facility_status"]
        if isinstance(fs, (str, bytes, dict)):
            return False
        fs = np.asarray(fs)
        if fs.shape != (n,):
            return False
        if fs.dtype == bool:
            y = fs.astype(float)
        elif fs.dtype.kind in "iuf":
            y = fs.astype(float)
            if not np.all(np.isfinite(y)) or not np.all(np.abs(y - np.round(y)) <= 1e-6):
                return False
            y = np.round(y)
            if not np.all((y == 0) | (y == 1)):
                return False
        else:
            return False

        # assignments: n x m binary matrix
        asg = solution["assignments"]
        if isinstance(asg, (str, bytes, dict)):
            return False
        asg = np.asarray(asg)
        if asg.shape != (n, m):
            return False
        if asg.dtype == bool:
            x = asg.astype(float)
        elif asg.dtype.kind in "iuf":
            x = asg.astype(float)
            if not np.all(np.isfinite(x)):
                return False
            xr = np.round(x)
            if not np.all(np.abs(x - xr) <= 1e-6) or not np.all((xr == 0) | (xr == 1)):
                return False
            x = xr
        else:
            return False

        # each customer served by exactly one facility
        if not np.all(x.sum(axis=0) == 1):
            return False
        # x_ij <= y_i
        if np.any(x > y[:, None]):
            return False
        # capacity
        load = x @ d
        if np.any(load > s * y + 1e-6 * np.maximum(1.0, s)):
            return False

        cost = float(f @ y + np.sum(c * x))
        if not np.isfinite(cost):
            return False
        # claimed objective must agree with the assignment actually returned
        if abs(claimed - cost) > 1e-6 * max(1.0, abs(cost)):
            return False

        opt = _optimal_value(f, s, d, c)
        if opt is None:
            return False
        if cost > opt + 1e-6 * max(1.0, abs(opt)):
            return False
        return True
    except Exception:
        return False
