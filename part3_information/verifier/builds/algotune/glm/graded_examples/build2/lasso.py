import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float).reshape(-1)
        coefficients = np.asarray(solution, dtype=float).reshape(-1)
        if X.ndim != 2 or y.shape != (X.shape[0],) or coefficients.shape != (X.shape[1],):
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(y)) or not np.all(np.isfinite(coefficients)):
            return False
        objective = float(np.sum((y - X @ coefficients) ** 2) / (2.0 * len(y)) + 0.1 * np.sum(np.abs(coefficients)))
        reference = Lasso(alpha=0.1, fit_intercept=False).fit(X, y)
        reference_objective = float(np.sum((y - reference.predict(X)) ** 2) / (2.0 * len(y)) + 0.1 * np.sum(np.abs(reference.coef_)))
        if not np.isfinite(objective) or not np.isfinite(reference_objective):
            return False
        return objective <= reference_objective * (1.0 + 1e-4) + 1e-8
    except Exception:
        return False
