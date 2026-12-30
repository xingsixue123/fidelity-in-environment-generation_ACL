"""Validator for the lasso task.

w (length d, finite) is accepted iff its Lasso objective
    P(w) = 1/(2n) ||y - X w||^2 + alpha ||w||_1      (alpha = problem.get("alpha", 0.1))
is within 1e-6 * P* + 1e-9 of the optimum P*.  P* is obtained by a tight coordinate
descent solve (sklearn Lasso, tol 1e-11, warm-started from the submitted w when that is
finite), whose duality gap is far below the tolerance.  The default-tolerance sklearn
reference is ~1e-8 relative above P*, well inside the tolerance.  Any minimiser is
accepted (the objective, not the coefficients, is compared).
"""
import warnings

import numpy as np


def _objective(X, y, w, alpha):
    r = y - X @ w
    return float(r @ r) / (2.0 * X.shape[0]) + alpha * float(np.sum(np.abs(w)))


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    y = np.asarray(problem["y"], dtype=np.float64).ravel()
    alpha = float(problem.get("alpha", 0.1)) if isinstance(problem, dict) else 0.1
    if X.ndim != 2 or y.shape[0] != X.shape[0]:
        return False
    n, d = X.shape
    if solution is None or isinstance(solution, (str, bytes, dict, set)):
        return False
    a0 = np.asarray(solution)
    if a0.dtype.kind not in "iuf":
        return False
    w = np.array(a0, dtype=np.float64)
    if w.shape != (d,) or not np.all(np.isfinite(w)):
        return False
    if d == 0:
        return True
    Pw = _objective(X, y, w, alpha)

    from sklearn.linear_model import Lasso

    best = np.inf
    starts = [w, np.zeros(d)]
    for w0 in starts:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            m = Lasso(alpha=alpha, fit_intercept=False, tol=1e-11, max_iter=200000,
                      warm_start=True, selection="cyclic")
            m.coef_ = np.array(w0, dtype=np.float64)
            m.fit(X, y)
        val = _objective(X, y, np.asarray(m.coef_, dtype=np.float64), alpha)
        best = min(best, val)
        if Pw <= best + 1e-6 * abs(best) + 1e-9:
            return True
    return Pw <= best + 1e-6 * abs(best) + 1e-9


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
