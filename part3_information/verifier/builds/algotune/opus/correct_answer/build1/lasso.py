"""Validator for the lasso task.

w (length d, finite reals) is accepted when its Lasso objective
    f(w) = 1/(2n) ||y - X w||^2 + 0.1 ||w||_1
is within  1e-5 * ||y||^2 / n  of the optimum f* (computed with scikit-learn's coordinate descent run to a duality-gap
tolerance of 1e-12).  For reference: scikit-learn's default stopping rule (used by the task's reference solve)
only guarantees a duality gap below 1e-4 * ||y||^2 / n; our tolerance is 10x tighter than that guarantee but ~100x
looser than what the reference achieves in practice.  Any minimiser (the optimum may be non-unique) is accepted.
"""
import warnings

import numpy as np

ALPHA = 0.1
GAP_TOL = 1e-5


def _objective(X, y, w):
    r = y - X @ w
    return 0.5 * float(r @ r) / X.shape[0] + ALPHA * float(np.sum(np.abs(w)))


def _optimum(X, y):
    from sklearn.linear_model import Lasso
    best = _objective(X, y, np.zeros(X.shape[1]))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for tol, it in ((1e-12, 100000), (1e-10, 1000000)):
            try:
                m = Lasso(alpha=ALPHA, fit_intercept=False, tol=tol, max_iter=it)
                m.fit(X, y)
                best = min(best, _objective(X, y, np.asarray(m.coef_, dtype=np.float64)))
                break
            except Exception:
                continue
    return best


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    y = np.asarray(problem["y"], dtype=np.float64).ravel()
    if X.ndim != 2 or y.shape[0] != X.shape[0]:
        return False
    n, d = X.shape
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    if isinstance(solution, np.ndarray):
        if solution.dtype == object or solution.dtype.kind not in "iuf":
            return False
        w = solution.astype(np.float64)
    else:
        if not isinstance(solution, (list, tuple)):
            return False
        vals = list(solution)
        w = np.empty(len(vals))
        for i, v in enumerate(vals):
            if v is None or isinstance(v, (bool, np.bool_, str, bytes, complex, np.complexfloating,
                                           list, tuple, dict, set, np.ndarray)):
                return False
            w[i] = float(v)
    if w.shape != (d,) or not np.all(np.isfinite(w)):
        return False
    if n == 0:
        return True
    f = _objective(X, y, w)
    f_star = _optimum(X, y)
    tol = GAP_TOL * float(y @ y) / n + 1e-12 * max(1.0, abs(f_star))
    return f <= f_star + tol
