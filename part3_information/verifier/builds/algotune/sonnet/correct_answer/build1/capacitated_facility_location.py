"""Validator for capacitated_facility_location.

Checks feasibility of the returned assignment exactly as in the model of the task description (binary x, binary y,
every customer served by exactly one facility, only open facilities serve, capacities respected), that the reported
objective_value equals the cost recomputed from the returned x / y, and that this cost is optimal up to a relative
tolerance of 3e-4 (HiGHS' default MIP gap is 1e-4, so the benchmark's own reference is only guaranteed to be
within 1e-4 of the optimum).  The optimum (a certified lower bound) is computed with an exact MIP (HiGHS).
"""
import numpy as np

_OPT_RTOL = 3e-4
_cache = {}


def _binary(x, shape=None):
    a = np.asarray(x)
    if a.dtype.kind not in "biuf":
        raise ValueError("bad dtype")
    a = a.astype(float)
    if shape is not None and a.shape != shape:
        raise ValueError("bad shape")
    if not np.all(np.isfinite(a)) or np.any(np.abs(a - np.rint(a)) > 1e-6):
        raise ValueError("not binary")
    r = np.rint(a)
    if np.any((r < 0) | (r > 1)):
        raise ValueError("not binary")
    return r


def _lower_bound(f, s, d, c):
    key = (f.tobytes(), s.tobytes(), d.tobytes(), c.tobytes())
    if key in _cache:
        return _cache[key]
    import scipy.sparse as sp
    from scipy.optimize import milp, LinearConstraint, Bounds
    n, m = c.shape
    cost = np.concatenate([f, c.ravel()])
    A1 = sp.hstack([sp.csr_matrix((m, n)), sp.hstack([sp.identity(m)] * n)]).tocsr()          # sum_i x_ij = 1
    A2 = sp.hstack([-sp.diags(s), sp.block_diag([d[None, :]] * n)]).tocsr()                     # sum_j d_j x_ij <= s_i y_i
    Y = sp.kron(sp.identity(n), np.ones((m, 1)))
    A3 = sp.hstack([-Y, sp.identity(n * m)]).tocsr()                                            # x_ij <= y_i
    A = sp.vstack([A1, A2, A3]).tocsc()
    lo = np.concatenate([np.ones(m), -np.inf * np.ones(n + n * m)])
    hi = np.concatenate([np.ones(m), np.zeros(n + n * m)])
    res = milp(cost, constraints=LinearConstraint(A, lo, hi), integrality=np.ones(len(cost)),
               bounds=Bounds(0, 1), options={"mip_rel_gap": 1e-6, "time_limit": 600})
    if res.x is None:
        raise RuntimeError("MIP failed")
    lb = getattr(res, "mip_dual_bound", None)
    if lb is None or not np.isfinite(lb) or res.status != 0:
        lb = res.fun if res.status == 0 else res.fun * (1 - 1e-9)
    lb = min(float(lb), float(res.fun))
    if len(_cache) > 8:
        _cache.clear()
    _cache[key] = lb
    return lb


def _is_solution(problem, solution):
    try:
        if not isinstance(solution, dict):
            return False
        f = np.asarray(problem["fixed_costs"], dtype=float)
        s = np.asarray(problem["capacities"], dtype=float)
        d = np.asarray(problem["demands"], dtype=float)
        c = np.asarray(problem["transportation_costs"], dtype=float)
        n, m = f.size, d.size
        if c.shape != (n, m) or s.shape != (n,):
            return False
        for k in ("objective_value", "facility_status", "assignments"):
            if k not in solution:
                return False
        obj = solution["objective_value"]
        if isinstance(obj, (bool, str, bytes)) or obj is None:
            return False
        obj = float(obj)
        if not np.isfinite(obj):
            return False
        y = _binary(solution["facility_status"], (n,))
        x = _binary(solution["assignments"], (n, m))
        # each customer served by exactly one facility
        if np.any(x.sum(axis=0) != 1):
            return False
        # only open facilities serve (x_ij <= y_i)
        if np.any(x > y[:, None]):
            return False
        # capacities
        load = x @ d
        if np.any(load > s * y + 1e-6 * np.maximum(1.0, s)):
            return False
        cost = float(f @ y + np.sum(c * x))
        if abs(obj - cost) > 1e-6 * max(1.0, abs(cost)):
            return False
        lb = _lower_bound(f, s, d, c)
        return bool(cost <= lb * (1 + _OPT_RTOL) + 1e-9)
    except Exception:
        return False


def _single_thread():
    try:
        from threadpoolctl import threadpool_limits
        return threadpool_limits(limits=1)
    except Exception:
        import contextlib
        return contextlib.nullcontext()


def is_solution(problem, solution):
    """Public entry point: never raises, runs BLAS/OpenMP single threaded (avoids thread oversubscription)."""
    try:
        try:
            ctx = _single_thread()
            ctx.__enter__()
        except Exception:
            ctx = None
        try:
            return bool(_is_solution(problem, solution))
        finally:
            if ctx is not None:
                try:
                    ctx.__exit__(None, None, None)
                except Exception:
                    pass
    except Exception:
        return False
