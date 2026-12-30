"""Validator for capacitated_facility_location.

Checks (all must hold):
  * solution is a dict with 'objective_value', 'facility_status', 'assignments' of the right shapes;
  * assignments are binary (|x - round(x)| <= 1e-6), every customer is served by exactly one facility,
    customers are only served by open facilities, and every open facility respects its capacity;
  * the objective recomputed from (facility_status, assignments) is within 1e-6 relative of the reported
    objective_value;
  * the recomputed objective is within 2e-4 relative of the true optimum (computed here with HiGHS MIP).
"""
import numpy as np

_CACHE = {}


def _num(x):
    """Strict float conversion of a scalar (bool/str/None rejected)."""
    if isinstance(x, (bool, np.bool_)) or x is None:
        raise ValueError("bad scalar")
    v = float(x)
    if not np.isfinite(v):
        raise ValueError("non-finite")
    return v


def _optimum(f, s, d, c):
    """Return a lower bound on / the optimal value of the CFLP (HiGHS via scipy.optimize.milp)."""
    import scipy.sparse as sp
    from scipy.optimize import milp, LinearConstraint, Bounds

    n, m = c.shape
    key = (f.tobytes(), s.tobytes(), d.tobytes(), c.tobytes())
    if key in _CACHE:
        return _CACHE[key]
    nv = n + n * m
    cost = np.concatenate([f, c.ravel()])
    # sum_i x_ij = 1
    A1 = sp.hstack([sp.csr_matrix((m, n)), sp.hstack([sp.identity(m, format="csr")] * n)]).tocsr()
    # sum_j d_j x_ij - s_i y_i <= 0
    A2 = sp.hstack([-sp.diags(s), sp.kron(sp.identity(n), sp.csr_matrix(d.reshape(1, -1)))]).tocsr()
    # x_ij - y_i <= 0
    Y = sp.kron(sp.identity(n), np.ones((m, 1)))
    A3 = sp.hstack([-Y, sp.identity(n * m)]).tocsr()
    cons = [LinearConstraint(A1, 1, 1), LinearConstraint(A2, -np.inf, 0), LinearConstraint(A3, -np.inf, 0)]
    res = milp(cost, constraints=cons, integrality=np.ones(nv), bounds=Bounds(0, 1),
               options={"mip_rel_gap": 1e-6, "time_limit": 600})
    if res.x is None:
        raise RuntimeError("reference MIP failed")
    best = float(res.fun)  # within mip_rel_gap=1e-6 of the optimum
    if len(_CACHE) > 16:
        _CACHE.clear()
    _CACHE[key] = best
    return best


def is_solution(problem, solution):
    try:
        f = np.asarray(problem["fixed_costs"], dtype=float)
        s = np.asarray(problem["capacities"], dtype=float)
        d = np.asarray(problem["demands"], dtype=float)
        c = np.asarray(problem["transportation_costs"], dtype=float)
        n, m = c.shape
        if f.shape != (n,) or s.shape != (n,) or d.shape != (m,):
            return False
        if not isinstance(solution, dict):
            return False
        for k in ("objective_value", "facility_status", "assignments"):
            if k not in solution:
                return False
        obj = _num(solution["objective_value"])

        # facility status: n booleans (bool / 0 / 1)
        st = solution["facility_status"]
        if isinstance(st, (str, bytes, dict)) or st is None:
            return False
        st = list(np.asarray(st).ravel()) if isinstance(st, np.ndarray) else list(st)
        if len(st) != n:
            return False
        y = np.zeros(n)
        for i, v in enumerate(st):
            if isinstance(v, (bool, np.bool_)):
                y[i] = 1.0 if v else 0.0
            else:
                fv = _num(v)
                if fv not in (0.0, 1.0):
                    return False
                y[i] = fv

        xa = solution["assignments"]
        if isinstance(xa, (str, bytes, dict)) or xa is None:
            return False
        xa = np.asarray(xa)
        if xa.dtype == object or xa.dtype.kind not in "fiub":
            return False
        xa = xa.astype(float)
        if xa.shape != (n, m) or not np.all(np.isfinite(xa)):
            return False
        x = np.rint(xa)
        if np.max(np.abs(xa - x)) > 1e-6 or x.min() < 0 or x.max() > 1:
            return False

        if np.any(x.sum(axis=0) != 1):
            return False
        if np.any(x > y[:, None]):
            return False
        load = x @ d
        if np.any(load > s * y * (1 + 1e-9) + 1e-9):
            return False

        cost = float(f @ y + np.sum(c * x))
        if abs(obj - cost) > 1e-6 * max(1.0, abs(cost)):
            return False
        opt = _optimum(f, s, d, c)
        return bool(cost <= opt * (1 + 2e-4) + 1e-9)
    except Exception:
        return False
