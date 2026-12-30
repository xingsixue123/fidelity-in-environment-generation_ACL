import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
            return False
        d = X.shape[1]
        w = np.asarray(solution, dtype=float)
        if w.shape != (d,):
            return False
        if not np.all(np.isfinite(w)):
            return False

        yscale = max(1.0, float(np.linalg.norm(y)))
        if np.max(np.abs(w)) > 1e6 * yscale and d > 0:
            return False

        alpha = 0.1
        n = X.shape[0]

        def objective(v):
            return float((1.0 / (2.0 * n)) * np.sum((y - X @ v) ** 2) + alpha * np.sum(np.abs(v)))

        clf = Lasso(alpha=alpha, fit_intercept=False)
        clf.fit(X, y)
        wref = clf.coef_
        opt = objective(wref)
        obj = objective(w)
        return bool(obj <= opt + 1e-6 * max(1.0, abs(opt)))
    except Exception:
        return False
