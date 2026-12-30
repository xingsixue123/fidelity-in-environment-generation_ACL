"""Validator for minimum_volume_ellipsoid.

solution = {"objective_value": f, "ellipsoid": {"X": X, "Y": Y}} describing {v : ||X v + Y|| <= 1}.  Accepted iff
  * X is a finite symmetric (1e-6 relative) positive definite d x d matrix and Y a finite d-vector,
  * every input point satisfies ||X a_i + Y|| <= 1 + 1e-6,
  * the reported objective_value equals -log det X (1e-6 relative),
  * the objective is optimal: with the (tiny) constraint violation scaled away, i.e.
        f_c = -log det X + d * log(max(1, max_i ||X a_i + Y||)),
    f_c <= f_opt + 1e-6 * max(1, |f_opt|), where f_opt is obtained from the convex program of the task statement
    solved with CVXPY/Clarabel (same model as the benchmark's reference; the same correction is applied to it).
"""
import numpy as np

_FEAS_TOL = 1e-6
_OBJ_RTOL = 1e-6
_cache = {}


def _reference_objective(P):
    key = (P.shape, P.tobytes())
    if key in _cache:
        return _cache[key]
    import cvxpy as cp
    n, d = P.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable(d)
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), [cp.norm(P @ X + Y[None, :], axis=1) <= 1])
    prob.solve(solver=cp.CLARABEL)
    if X.value is None or prob.status not in ("optimal", "optimal_inaccurate"):
        raise RuntimeError("reference solve failed")
    Xv, Yv = X.value, Y.value
    sign, ld = np.linalg.slogdet(0.5 * (Xv + Xv.T))
    mx = float(np.max(np.linalg.norm(P @ Xv + Yv[None, :], axis=1)))
    f = float(-ld + d * np.log(max(1.0, mx)))
    if len(_cache) > 8:
        _cache.clear()
    _cache[key] = f
    return f


def _num(x):
    a = np.asarray(x)
    if a.dtype.kind not in "biuf":
        raise ValueError("bad dtype")
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        raise ValueError("non finite")
    return a


def _is_solution(problem, solution):
    try:
        P = _num(problem["points"])
        if P.ndim != 2:
            return False
        n, d = P.shape
        if not isinstance(solution, dict) or not isinstance(solution.get("ellipsoid"), dict):
            return False
        ell = solution["ellipsoid"]
        if "X" not in ell or "Y" not in ell or "objective_value" not in solution:
            return False
        obj = solution["objective_value"]
        if isinstance(obj, (bool, str, bytes)) or obj is None:
            return False
        obj = float(obj)
        X = _num(ell["X"])
        Y = _num(ell["Y"])
        if X.shape != (d, d) or Y.shape != (d,) or not np.isfinite(obj):
            return False
        if np.max(np.abs(X - X.T)) > 1e-6 * max(1.0, np.max(np.abs(X))):
            return False
        Xs = 0.5 * (X + X.T)
        w = np.linalg.eigvalsh(Xs)
        if w[0] <= 0:
            return False
        logdet = float(np.sum(np.log(w)))
        f = -logdet
        if abs(obj - f) > _OBJ_RTOL * max(1.0, abs(f)):
            return False
        mx = float(np.max(np.linalg.norm(P @ Xs + Y[None, :], axis=1)))
        if not mx <= 1.0 + _FEAS_TOL:
            return False
        fc = f + d * np.log(max(1.0, mx))
        fopt = _reference_objective(P)
        return bool(fc <= fopt + _OBJ_RTOL * max(1.0, abs(fopt)))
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
