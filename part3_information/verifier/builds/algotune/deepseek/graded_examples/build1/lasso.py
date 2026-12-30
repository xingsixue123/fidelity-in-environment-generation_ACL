"""Validator for the Lasso regression task."""
import numpy as np
from sklearn import linear_model


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
            return False
        n, d = X.shape
        if n <= 0:
            return False
        w = np.asarray(solution, dtype=float)
        if w.shape != (d,):
            return False
        if not np.all(np.isfinite(w)):
            return False

        alpha = 0.1
        obj = float(np.sum((y - X @ w) ** 2) / (2.0 * n) + alpha * np.sum(np.abs(w)))

        clf = linear_model.Lasso(alpha=alpha, fit_intercept=False)
        clf.fit(X, y)
        w_ref = np.asarray(clf.coef_, dtype=float)
        ref_obj = float(np.sum((y - X @ w_ref) ** 2) / (2.0 * n) + alpha * np.sum(np.abs(w_ref)))

        if obj > ref_obj + 1e-6 * max(1.0, abs(ref_obj)):
            return False
        return True
    except Exception:
        return False
