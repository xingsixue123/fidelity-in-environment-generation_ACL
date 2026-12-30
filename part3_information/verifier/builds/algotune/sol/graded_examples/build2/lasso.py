import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        y = np.asarray(problem['y'], dtype=float)
        w = np.asarray(solution, dtype=float)
        n, d = X.shape
        if w.shape != (d,) or not np.isfinite(w).all():
            return False
        ref = Lasso(alpha=0.1, fit_intercept=False).fit(X, y).coef_
        def obj(v):
            return np.linalg.norm(y - X @ v) ** 2 / (2 * n) + 0.1 * np.sum(abs(v))
        return bool(obj(w) <= obj(ref) + 1e-5 * max(1.0, obj(ref)))
    except Exception:
        return False
