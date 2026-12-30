"""Validator for minimum_volume_ellipsoid.

solution = {"objective_value": f, "ellipsoid": {"X": d x d, "Y": d}}.
Checks: X symmetric (rel 1e-6) positive definite, Y finite; every point satisfies |X a_i + Y| <= 1 + 1e-6; the reported
objective equals -logdet X (|diff| <= 1e-5 (1+|f|)); and -logdet X <= f* + 1e-5 (1+|f*|) where f* is the optimum, re-solved
independently as a convex program (cvxpy/Clarabel).  Objective tolerance is intentionally of the same order as the
solver accuracy of the reference.
"""
import numpy as np

_FEAS = 1e-6
_OPT = 1e-5


def _arr(x, shape):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USVc":
        raise ValueError
    a = a.astype(float)
    if a.shape != shape or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _solve_opt(P):
    import cvxpy as cp
    n, d = P.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable(d)
    cons = [cp.norm(X @ P.T + cp.reshape(Y, (d, 1), order="C") @ np.ones((1, n)), 2, axis=0) <= 1]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ("optimal", "optimal_inaccurate"):
        raise RuntimeError("reference solve failed")
    return float(prob.value)


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=float)
    if P.ndim != 2 or not np.all(np.isfinite(P)):
        return False
    n, d = P.shape
    if not isinstance(solution, dict) or "objective_value" not in solution or "ellipsoid" not in solution:
        return False
    el = solution["ellipsoid"]
    if not isinstance(el, dict) or "X" not in el or "Y" not in el:
        return False
    obj = solution["objective_value"]
    if isinstance(obj, (bool, np.bool_, str, bytes)) or obj is None:
        return False
    obj = float(np.asarray(obj, dtype=float).reshape(()))
    if not np.isfinite(obj):
        return False
    X = _arr(el["X"], (d, d))
    Y = _arr(el["Y"], (d,))
    sx = float(np.max(np.abs(X)))
    if np.max(np.abs(X - X.T)) > 1e-6 * max(1.0, sx):
        return False
    Xs = 0.5 * (X + X.T)
    sign, logdet = np.linalg.slogdet(Xs)
    if sign <= 0 or not np.isfinite(logdet):
        return False
    if np.min(np.linalg.eigvalsh(Xs)) <= 0:
        return False
    val = -float(logdet)
    # feasibility
    Z = P @ X.T + Y[None, :]
    if np.max(np.linalg.norm(Z, axis=1)) > 1.0 + _FEAS:
        return False
    if abs(obj - val) > 1e-5 * (1.0 + abs(val)):
        return False
    fstar = _solve_opt(P)
    return val <= fstar + _OPT * (1.0 + abs(fstar))


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):  # multi-threaded BLAS/LAPACK is pathologically slow for these sizes
            return bool(_check(problem, solution))
    except Exception:
        return False
