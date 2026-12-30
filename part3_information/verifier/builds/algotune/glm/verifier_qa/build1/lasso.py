import numpy as np
from sklearn.linear_model import Lasso


def objective(X, y, coefficients):
    coefficients = np.asarray(coefficients, dtype=float)
    return float(np.sum((y - X @ coefficients) ** 2) / (2 * len(y)) + 0.1 * np.sum(np.abs(coefficients)))


def is_solution(problem, solution):
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        if X.ndim != 2 or y.shape != (X.shape[0],) or len(solution) != X.shape[1]:
            return False
        coefficients = np.asarray(solution, dtype=float)
        if coefficients.shape != (X.shape[1],) or not np.isfinite(coefficients).all():
            return False
        try:
            reference = Lasso(alpha=0.1, fit_intercept=False).fit(X, y).coef_
        except Exception:
            reference = np.zeros(X.shape[1])
        return objective(X, y, coefficients) <= objective(X, y, reference) + 1e-5
    except Exception:
        return False
