"""Validator for lasso.

Solution: d finite coefficients (list / 1-D array; a (d,1) or (1,d) array is also accepted).  Accepted iff its
Lasso objective (1/(2n))||y - Xw||^2 + 0.1 ||w||_1 is no worse than the objective of the benchmark reference
(sklearn Lasso(alpha=0.1, fit_intercept=False), deterministic coordinate descent) plus
1e-5 * max(1, |f_ref|).  Better (more converged) solutions are always accepted.
"""
import numpy as np

_ALPHA = 0.1
_TOL = 1e-5


def _obj(X, y, w):
    r = y - X @ w
    return float(r @ r) / (2.0 * X.shape[0]) + _ALPHA * float(np.sum(np.abs(w)))


def _reference(X, y):
    from sklearn import linear_model
    try:
        clf = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False)
        clf.fit(X, y)
        return np.asarray(clf.coef_, dtype=float).ravel()
    except Exception:
        return np.zeros(X.shape[1])


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=float)
    y = np.asarray(problem["y"], dtype=float).ravel()
    if X.ndim != 2 or y.shape[0] != X.shape[0]:
        return False
    d = X.shape[1]
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    w = np.asarray(solution)
    if w.dtype == object or w.dtype.kind not in "iuf":
        return False
    if not (w.shape == (d,) or w.shape == (d, 1) or w.shape == (1, d)):
        return False
    w = w.astype(float).ravel()
    if not np.all(np.isfinite(w)):
        return False
    f_sol = _obj(X, y, w)
    f_ref = _obj(X, y, _reference(X, y))
    return f_sol <= f_ref + _TOL * max(1.0, abs(f_ref))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
