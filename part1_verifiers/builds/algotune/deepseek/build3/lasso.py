"""Validator for the Lasso regression task."""
import numpy as np
from sklearn import linear_model


ALPHA = 0.1


def _objective(X, y, w):
    n = X.shape[0]
    residual = y - X @ w
    return float(0.5 / n * np.dot(residual, residual) + ALPHA * np.sum(np.abs(w)))


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
            return False
        d = X.shape[1]
        w = np.asarray(solution, dtype=float)
        if w.shape != (d,) or not np.all(np.isfinite(w)):
            return False

        user_obj = _objective(X, y, w)

        # High-accuracy reference: the objective is convex, so any w has
        # objective >= optimum.  Accept if the user is no worse than the
        # reference (up to numerical tolerance).
        clf = linear_model.Lasso(alpha=ALPHA, fit_intercept=False, tol=1e-9, max_iter=100000)
        clf.fit(X, y)
        ref_obj = _objective(X, y, np.asarray(clf.coef_, dtype=float))
        return user_obj <= ref_obj + 1e-5 * max(1.0, abs(ref_obj)) + 1e-8
    except Exception:
        return False
