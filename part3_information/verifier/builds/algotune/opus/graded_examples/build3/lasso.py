"""Validator for lasso (alpha = 0.1, no intercept).

Accepted iff the answer is a finite real vector w of length d whose Lasso objective
f(w) = ||y - Xw||^2 / (2n) + 0.1 ||w||_1 is at most f(w_ref) * (1 + 1e-6) (+1e-12), where w_ref is the reference
sklearn Lasso solution. (Relative noise 1e-2 on w raises f by ~1e-4 relative; the reference itself is within
~1e-7 of the true optimum.)
"""
import numpy as np

_ALPHA = 0.1
_REL = 1e-6


def _obj(X, y, w):
    r = y - X @ w
    return 0.5 * float(r @ r) / X.shape[0] + _ALPHA * float(np.sum(np.abs(w)))


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    y = np.asarray(problem["y"], dtype=np.float64)
    if X.ndim != 2 or y.shape != (X.shape[0],):
        return False
    d = X.shape[1]
    if isinstance(solution, (str, bytes, dict)) or solution is None:
        return False
    w = np.asarray(solution)
    if w.dtype == object or w.dtype.kind not in "iuf" or w.shape != (d,):
        return False
    w = w.astype(np.float64)
    if not np.all(np.isfinite(w)):
        return False
    from sklearn import linear_model
    try:
        w_ref = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False).fit(X, y).coef_
        f_ref = _obj(X, y, w_ref)
    except Exception:
        f_ref = _obj(X, y, np.zeros(d))
    f = _obj(X, y, w)
    return bool(f <= f_ref * (1.0 + _REL) + 1e-12)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
