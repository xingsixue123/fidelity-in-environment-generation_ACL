import numpy as np


def _to_float_array(x):
    a = np.asarray(x, dtype=float)
    return a


def _as_bool(v):
    # accepts bool / numpy bool / the integers 0 and 1
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (int, np.integer)) and int(v) in (0, 1):
        return bool(v)
    raise ValueError("not a boolean")


def _optimal_value(fixed, cap, dem, trans):
    """Exact optimum of the CFLP (MIP, zero gap). Returns None if it cannot be computed."""
    from scipy.optimize import milp, LinearConstraint, Bounds
    from scipy.sparse import coo_matrix, csr_matrix
    n = fixed.size
    m = dem.size
    nv = n + n * m  # y_i, then x_ij (i-major)
    c = np.concatenate([fixed, trans.reshape(-1)])
    ii, jj = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    xi = (n + ii * m + jj).reshape(-1)
    # sum_i x_ij = 1
    A1 = coo_matrix((np.ones(n * m), (jj.reshape(-1), xi)), shape=(m, nv))
    # sum_j d_j x_ij - s_i y_i <= 0
    A2 = coo_matrix((np.concatenate([np.tile(dem, n), -cap]),
                     (np.concatenate([ii.reshape(-1), np.arange(n)]), np.concatenate([xi, np.arange(n)]))),
                    shape=(n, nv))
    # x_ij - y_i <= 0
    rr = np.arange(n * m)
    A3 = coo_matrix((np.concatenate([np.ones(n * m), -np.ones(n * m)]),
                     (np.concatenate([rr, rr]), np.concatenate([xi, ii.reshape(-1)]))), shape=(n * m, nv))
    cons = [
        LinearConstraint(csr_matrix(A1), np.ones(m), np.ones(m)),
        LinearConstraint(csr_matrix(A2), -np.inf, np.zeros(n)),
        LinearConstraint(csr_matrix(A3), -np.inf, np.zeros(n * m)),
    ]
    res = milp(c, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0, 1),
               options={"mip_rel_gap": 1e-9, "presolve": True})
    if res.status != 0 or res.fun is None:
        return None
    return float(res.fun)


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict):
            return False
        fixed = _to_float_array(problem["fixed_costs"]).reshape(-1)
        cap = _to_float_array(problem["capacities"]).reshape(-1)
        dem = _to_float_array(problem["demands"]).reshape(-1)
        trans = _to_float_array(problem["transportation_costs"])
        n, m = fixed.size, dem.size
        trans = trans.reshape(n, m)

        if not all(k in solution for k in ("objective_value", "facility_status", "assignments")):
            return False

        # ---- facility_status
        fs = solution["facility_status"]
        if isinstance(fs, np.ndarray):
            fs = fs.tolist()
        if not isinstance(fs, (list, tuple)) or len(fs) != n:
            return False
        y = np.array([_as_bool(v) for v in fs], dtype=bool)

        # ---- assignments
        xa = solution["assignments"]
        if isinstance(xa, np.ndarray):
            if xa.dtype == object:
                return False
        x = np.asarray(xa, dtype=float)
        if x.shape != (n, m):
            return False
        if not np.all(np.isfinite(x)):
            return False
        # binary variables (tiny numerical noise tolerated)
        if np.max(np.abs(x - np.round(x))) > 1e-6:
            return False
        x = np.round(x)
        if x.min() < 0 or x.max() > 1:
            return False

        # ---- reported objective
        ov = solution["objective_value"]
        if isinstance(ov, (bool, np.bool_)):
            return False
        ov = float(ov)
        if not np.isfinite(ov):
            return False

        # ---- feasibility
        if not np.all(x.sum(axis=0) == 1):
            return False
        load = x @ dem
        cap_eff = np.where(y, cap, 0.0)
        tol = 1e-6 * max(1.0, float(np.max(np.abs(cap))) if cap.size else 1.0)
        if np.any(load > cap_eff + tol):
            return False
        # x_ij <= y_i
        if np.any(x > y[:, None].astype(float)):
            return False

        # ---- objective of the submitted solution (facilities declared open pay their fixed cost)
        obj = float(fixed[y].sum() + (trans * x).sum())
        if abs(obj - ov) > 1e-5 * max(1.0, abs(obj)):
            return False

        opt = _optimal_value(fixed, cap, dem, trans)
        if opt is None:
            return False
        # HiGHS (the reference) stops at a relative gap of 1e-4 by default
        if obj > opt + 1e-4 * max(1.0, abs(opt)):
            return False
        return True
    except Exception:
        return False
