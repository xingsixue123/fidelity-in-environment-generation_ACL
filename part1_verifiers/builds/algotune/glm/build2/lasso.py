import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        coefficients = np.asarray(solution, dtype=float)
        if X.ndim != 2 or y.ndim != 1 or coefficients.ndim != 1 or len(y) != len(X) or len(coefficients) != X.shape[1]:
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(y)) or not np.all(np.isfinite(coefficients)):
            return False
        residual = y - X @ coefficients
        objective = float(residual @ residual / (2 * len(y)) + 0.1 * np.sum(np.abs(coefficients)))
        reference_model = Lasso(alpha=0.1, fit_intercept=False).fit(X, y)
        residual = y - X @ reference_model.coef_
        reference = float(residual @ residual / (2 * len(y)) + 0.1 * np.sum(np.abs(reference_model.coef_)))
        return objective <= reference + 1e-5 * (1.0 + abs(reference))
    except Exception:
        return False
