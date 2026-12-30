"""Validator for lasso.

solution = list/array of d finite floats w. Accepted iff the Lasso objective
    (1/(2m)) ||y - X w||^2 + 0.1 ||w||_1
of w is within 1e-6 (relative) of the optimum, which is computed here with sklearn's coordinate descent at a very
tight tolerance (tol=1e-12). (The sklearn default used by the reference is ~1e-7 relative, a looser sklearn tol=1e-3
gives ~1e-6..5e-6 and is rejected.) Wrong length, NaN/inf entries, non-numeric content are rejected.
"""
import warnings
import numpy as np

_CACHE = {}


def _objective(X, y, w, alpha=0.1):
    r = y - X @ w
    return 0.5 / len(y) * float(r @ r) + alpha * float(np.abs(w).sum())


def _optimum(X, y):
    from sklearn.linear_model import Lasso

    key = (X.shape, hash(X.tobytes()), hash(y.tobytes()))
    if key in _CACHE:
        return _CACHE[key]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        w = Lasso(alpha=0.1, fit_intercept=False, tol=1e-12, max_iter=200000).fit(X, y).coef_
    best = _objective(X, y, w)
    best = min(best, _objective(X, y, np.zeros(X.shape[1])))
    if len(_CACHE) > 32:
        _CACHE.clear()
    _CACHE[key] = best
    return best


def is_solution(problem, solution):
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float).ravel()
        if X.ndim != 2 or X.shape[0] != y.shape[0] or not (np.all(np.isfinite(X)) and np.all(np.isfinite(y))):
            return False
        if isinstance(solution, (str, bytes, dict)) or solution is None:
            return False
        w = np.asarray(solution)
        if w.dtype == object or w.dtype.kind not in "fiu":
            return False
        w = w.astype(float)
        if w.ndim != 1 or w.shape[0] != X.shape[1] or not np.all(np.isfinite(w)):
            return False
        obj = _objective(X, y, w)
        opt = _optimum(X, y)
        return bool(obj <= opt * (1 + 1e-6) + 1e-12)
    except Exception:
        return False
