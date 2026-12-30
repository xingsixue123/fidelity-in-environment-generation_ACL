"""Validator for minimum_volume_ellipsoid.

solution = {'objective_value': float, 'ellipsoid': {'X': d x d, 'Y': d}} describing {v : |X v + Y| <= 1}.
Accepted iff
  * X is real, finite, symmetric (|X - X^T|_max <= 1e-8 max(1,|X|_max)) and positive definite;
  * every point is covered: max_i |X a_i + Y|_2 <= 1 + 1e-6;
  * the objective f(X) = -log det X (recomputed from X) is within 1e-6*max(1,|f*|) of the optimum f* (solved here
    with CVXPY + Clarabel, the same convex program as the reference), and the reported objective_value equals f(X)
    within 1e-6*max(1,|f|).
"""
import numpy as np

_CACHE = {}


def _optimum(P):
    import cvxpy as cp

    key = (P.shape, P.tobytes())
    if key in _CACHE:
        return _CACHE[key]
    n, d = P.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable(d)
    # one second-order cone per point: |X a_i + Y| <= 1
    expr = X @ P.T + cp.reshape(Y, (d, 1), order="C") @ np.ones((1, n))
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), [cp.SOC(np.ones(n), expr, axis=0)])
    prob.solve(solver=cp.CLARABEL)
    if prob.status not in ("optimal", "optimal_inaccurate") or prob.value is None:
        raise RuntimeError("reference solve failed")
    val = float(prob.value)
    if len(_CACHE) > 16:
        _CACHE.clear()
    _CACHE[key] = val
    return val


def _real(x, shape):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "fiu":
        raise ValueError
    a = a.astype(float)
    if a.shape != shape or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def is_solution(problem, solution):
    try:
        P = np.asarray(problem["points"], dtype=float)
        if P.ndim != 2 or not np.all(np.isfinite(P)):
            return False
        n, d = P.shape
        if not isinstance(solution, dict) or "ellipsoid" not in solution or "objective_value" not in solution:
            return False
        e = solution["ellipsoid"]
        if not isinstance(e, dict) or "X" not in e or "Y" not in e:
            return False
        X = _real(e["X"], (d, d))
        Y = _real(e["Y"], (d,))
        ov = solution["objective_value"]
        if isinstance(ov, (bool, np.bool_)) or ov is None:
            return False
        ov = float(ov)
        if not np.isfinite(ov):
            return False
        if np.max(np.abs(X - X.T)) > 1e-8 * max(1.0, float(np.max(np.abs(X)))):
            return False
        Xs = (X + X.T) / 2.0
        if np.linalg.eigvalsh(Xs)[0] <= 0:
            return False
        viol = float(np.max(np.linalg.norm(P @ X.T + Y[None, :], axis=1)))
        if viol > 1.0 + 1e-6:
            return False
        f = -float(np.linalg.slogdet(Xs)[1])
        if abs(ov - f) > 1e-6 * max(1.0, abs(f)):
            return False
        fstar = _optimum(P)
        return bool(f <= fstar + 1e-6 * max(1.0, abs(fstar)))
    except Exception:
        return False
