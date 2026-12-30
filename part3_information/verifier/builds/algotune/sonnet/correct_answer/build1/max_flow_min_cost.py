"""Validator for max_flow_min_cost.

solution = n x n array of edge flows.  Accepted iff
  * 0 <= flow[i][j] <= capacity[i][j] (so no flow on non-edges), tolerance 1e-6,
  * flow is conserved at every node other than s and t (tolerance 1e-6),
  * the net flow leaving s equals the maximum s-t flow value, and
  * its total cost sum(flow * cost) equals the minimum cost among maximum flows (relative tolerance 1e-6).
Maximum flow value and minimum cost are recomputed with two exact LPs (HiGHS; the constraint matrix is totally
unimodular, so the optimum is the integral one).  Integral flows are expected but fractional optimal flows are
accepted as well.
"""
import numpy as np

_TOL = 1e-6
_cache = {}


def _lp_values(cap, cost, s, t):
    import scipy.sparse as sp
    from scipy.optimize import linprog
    n = cap.shape[0]
    I, J = np.nonzero(cap > 0)
    m = len(I)
    if m == 0:
        return 0.0, 0.0
    # node-arc incidence: row v, column e : +1 if e leaves v, -1 if e enters v
    rows = np.concatenate([I, J])
    cols = np.concatenate([np.arange(m), np.arange(m)])
    vals = np.concatenate([np.ones(m), -np.ones(m)])
    B = sp.csr_matrix((vals, (rows, cols)), shape=(n, m))
    keep = [v for v in range(n) if v != s and v != t]
    ub = cap[I, J].astype(float)
    bounds = np.column_stack([np.zeros(m), ub])
    Bk = B[keep] if keep else None
    bs = B[s]
    # phase 1: maximum flow value
    kw = dict(A_eq=Bk, b_eq=np.zeros(len(keep))) if keep else {}
    r1 = linprog(-np.asarray(bs.todense()).ravel(), bounds=bounds, method="highs", **kw)
    if r1.status != 0:
        raise RuntimeError("max flow LP failed")
    value = -r1.fun
    integral = bool(np.all(cap == np.rint(cap)))
    if integral:
        value = float(np.rint(value))
    # phase 2: minimum cost among flows of that value
    A2 = sp.vstack([Bk, bs]) if keep else bs
    b2 = np.concatenate([np.zeros(len(keep)), [value]])
    r2 = linprog(cost[I, J].astype(float), A_eq=A2, b_eq=b2, bounds=bounds, method="highs")
    if r2.status != 0:
        raise RuntimeError("min cost LP failed")
    return float(value), float(r2.fun)


def _is_solution(problem, solution):
    try:
        cap = np.asarray(problem["capacity"])
        cost = np.asarray(problem["cost"])
        s, t = int(problem["s"]), int(problem["t"])
        if cap.dtype.kind not in "biuf" or cost.dtype.kind not in "biuf":
            return False
        cap = cap.astype(float)
        cost = cost.astype(float)
        n = cap.shape[0]
        if cap.shape != (n, n) or cost.shape != (n, n) or s == t or not (0 <= s < n and 0 <= t < n):
            return False
        F = np.asarray(solution)
        if F.dtype.kind not in "biuf" or F.shape != (n, n):
            return False
        F = F.astype(float)
        if not np.all(np.isfinite(F)):
            return False
        if np.any(F < -_TOL) or np.any(F > cap + _TOL * np.maximum(1.0, cap)):
            return False
        out = F.sum(axis=1)
        inn = F.sum(axis=0)
        net = out - inn
        mask = np.ones(n, dtype=bool)
        mask[[s, t]] = False
        if np.any(np.abs(net[mask]) > _TOL * max(1.0, float(cap.max()))):
            return False
        key = (cap.tobytes(), cost.tobytes(), s, t)
        if key not in _cache:
            if len(_cache) > 8:
                _cache.clear()
            _cache[key] = _lp_values(cap, cost, s, t)
        value, opt_cost = _cache[key]
        if abs(net[s] - value) > _TOL * max(1.0, value):
            return False
        if abs(-net[t] - value) > _TOL * max(1.0, value):
            return False
        c = float(np.sum(F * cost))
        return bool(c <= opt_cost + _TOL * max(1.0, abs(opt_cost)) and c >= opt_cost - _TOL * max(1.0, abs(opt_cost)))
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
