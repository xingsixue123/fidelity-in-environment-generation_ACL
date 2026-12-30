import math

import numpy as np
from sklearn import linear_model


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        if X.ndim != 2 or y.shape != (len(X),) or len(X) == 0:
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(y)):
            return False
        w = np.asarray(solution, dtype=float)
        if w.shape != (X.shape[1],) or not np.all(np.isfinite(w)):
            return False

        residual = y - X @ w
        objective = float(np.dot(residual, residual) / (2.0 * len(X)) + 0.1 * np.sum(np.abs(w)))
        model = linear_model.Lasso(alpha=0.1, fit_intercept=False)
        model.fit(X, y)
        reference = float(np.dot(y - X @ model.coef_, y - X @ model.coef_) / (2.0 * len(X))
                          + 0.1 * np.sum(np.abs(model.coef_)))
        if not math.isfinite(objective) or not math.isfinite(reference):
            return False
        return objective <= reference + 1e-5 * max(1.0, abs(reference))
    except Exception:
        return False
