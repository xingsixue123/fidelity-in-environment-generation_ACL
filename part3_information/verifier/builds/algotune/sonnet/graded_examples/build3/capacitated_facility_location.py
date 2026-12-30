import math
import numpy as np


def _real_scalar(v):
    if isinstance(v, (bool, np.bool_)):
        return None
    if isinstance(v, (int, float, np.integer, np.floating)):
        f = float(v)
        return f
    if isinstance(v, np.ndarray) and v.ndim == 0 and v.dtype.kind in "iuf":
        return float(v)
    return None


def _solve_opt(fc, cap, dem, tc):
    """Exact (tight-gap) MIP optimum with HiGHS via scipy.optimize.milp.
    Returns (status, value): status 'opt' or 'infeasible' or 'fail'."""
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import lil_matrix, csr_matrix
    import scipy.sparse as sp

    n, m = tc.shape
    # variables: y (n), x (n*m) row-major x[i, j] -> n + i*m + j
    nv = n + n * m
    c = np.concatenate([fc, tc.reshape(-1)])
    rows, cols, vals = [], [], []
    lb, ub = [], []
    r = 0
    # sum_i x_ij == 1
    for j in range(m):
        for i in range(n):
            rows.append(r); cols.append(n + i * m + j); vals.append(1.0)
        lb.append(1.0); ub.append(1.0); r += 1
    # sum_j d_j x_ij - s_i y_i <= 0
    for i in range(n):
        for j in range(m):
            rows.append(r); cols.append(n + i * m + j); vals.append(dem[j])
        rows.append(r); cols.append(i); vals.append(-cap[i])
        lb.append(-np.inf); ub.append(0.0); r += 1
    # x_ij - y_i <= 0
    for i in range(n):
        for j in range(m):
            rows.append(r); cols.append(n + i * m + j); vals.append(1.0)
            rows.append(r); cols.append(i); vals.append(-1.0)
            lb.append(-np.inf); ub.append(0.0); r += 1
    A = sp.csr_matrix((vals, (rows, cols)), shape=(r, nv))
    res = milp(c, constraints=LinearConstraint(A, np.array(lb), np.array(ub)),
               integrality=np.ones(nv), bounds=Bounds(np.zeros(nv), np.ones(nv)),
               options={"mip_rel_gap": 1e-8, "disp": False})
    if res.status == 0 and res.x is not None:
        return "opt", float(res.fun)
    if res.status == 2:
        return "infeasible", None
    return "fail", None


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        fc = np.asarray(problem["fixed_costs"], dtype=float).reshape(-1)
        cap = np.asarray(problem["capacities"], dtype=float).reshape(-1)
        dem = np.asarray(problem["demands"], dtype=float).reshape(-1)
        tc = np.asarray(problem["transportation_costs"], dtype=float)
        n, m = fc.size, dem.size
        if tc.shape != (n, m) or cap.size != n:
            return False
        for k in ("objective_value", "facility_status", "assignments"):
            if k not in solution:
                return False

        status, opt = _solve_opt(fc, cap, dem, tc)
        obj = _real_scalar(solution["objective_value"])
        if status == "infeasible":
            # no feasible assignment exists: the only correct answer is an infinite objective
            return obj is not None and math.isinf(obj) and obj > 0
        if status != "opt":
            return False

        if obj is None or not math.isfinite(obj):
            return False

        # facility status: list of n booleans (0/1 numbers tolerated)
        fs = solution["facility_status"]
        if isinstance(fs, (str, bytes, dict)):
            return False
        fs_list = list(fs) if not isinstance(fs, np.ndarray) else fs.reshape(-1).tolist()
        if len(fs_list) != n:
            return False
        y = np.zeros(n)
        for i, v in enumerate(fs_list):
            if isinstance(v, (bool, np.bool_)):
                y[i] = 1.0 if v else 0.0
            elif isinstance(v, (int, float, np.integer, np.floating)) and float(v) in (0.0, 1.0):
                y[i] = float(v)
            else:
                return False

        # assignments: n x m, binary
        try:
            x = np.asarray(solution["assignments"], dtype=float)
        except Exception:
            return False
        if x.shape != (n, m) or not np.all(np.isfinite(x)):
            return False
        xr = np.round(x)
        if np.max(np.abs(x - xr), initial=0.0) > 1e-6:
            return False
        if xr.min(initial=0.0) < 0 or xr.max(initial=0.0) > 1:
            return False
        xr = xr.astype(float)
        # every customer served by exactly one facility
        if not np.all(xr.sum(axis=0) == 1):
            return False
        # x_ij <= y_i
        if np.any(xr > y[:, None]):
            return False
        # capacity
        load = xr @ dem
        if np.any(load > cap * y + 1e-6 * np.maximum(1.0, cap)):
            return False
        cost = float(fc @ y + np.sum(tc * xr))
        # reported objective consistent with the assignment
        if abs(obj - cost) > 1e-4 * max(1.0, abs(cost)):
            return False
        # optimality (reference MIP is solved to a 1e-4 relative gap by default)
        if cost > opt * (1.0 + 2e-4) + 1e-6:
            return False
        return True
    except Exception:
        return False
