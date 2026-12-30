"""Validator for lasso.

Accept iff the answer is a finite 1-D vector w of length d (list or array) whose Lasso objective
f(w) = ||y - Xw||^2 / (2n) + 0.1 * ||w||_1 is at most f(w_ref) + 1e-6 * max(1, |f(w_ref)|), where
w_ref is the benchmark reference (sklearn Lasso(alpha=0.1, fit_intercept=False), deterministic).
"""
import numpy as np

_ALPHA = 0.1
_RTOL = 1e-6


def _objective(X, y, w):
    n = X.shape[0]
    r = y - X @ w
    return float(r @ r) / (2.0 * n) + _ALPHA * float(np.sum(np.abs(w)))


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float).ravel()
        if X.ndim != 2 or X.shape[0] != y.shape[0]:
            return False
        d = X.shape[1]
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        try:
            w = np.asarray(solution)
        except Exception:
            return False
        if w.dtype.kind not in "iuf" or w.shape != (d,):
            return False
        w = w.astype(float)
        if not np.all(np.isfinite(w)):
            return False
        from sklearn import linear_model

        clf = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False)
        clf.fit(X, y)
        f_ref = _objective(X, y, np.asarray(clf.coef_, dtype=float))
        f_sol = _objective(X, y, w)
        if not np.isfinite(f_sol):
            return False
        return bool(f_sol <= f_ref + _RTOL * max(1.0, abs(f_ref)))
    except Exception:
        return False
