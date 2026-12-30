import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float).ravel()
        if x.ndim != 2 or y.shape != (x.shape[0],):
            return False
        if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
            return False
        w = np.asarray(solution, dtype=float).ravel()
        if w.shape != (x.shape[1],) or not np.all(np.isfinite(w)):
            return False
        n = len(y)
        alpha = 0.1
        value = float(0.5 * np.sum((y - x @ w) ** 2) / n + alpha * np.sum(np.abs(w)))
        model = Lasso(alpha=alpha, fit_intercept=False, tol=1e-9, max_iter=200000).fit(x, y)
        ref_w = np.asarray(model.coef_, dtype=float).ravel()
        ref = float(0.5 * np.sum((y - x @ ref_w) ** 2) / n + alpha * np.sum(np.abs(ref_w)))
        return value <= ref + 1e-6 * max(1.0, abs(ref)) + 1e-7
    except Exception:
        return False
