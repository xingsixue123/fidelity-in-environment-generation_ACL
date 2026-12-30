import numpy as np
from _validator_common import is_vector


def is_solution(problem, solution):
    try:
        if not isinstance(problem, dict) or not isinstance(solution, (list, tuple)):
            return False
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
            return False
        if not is_vector(solution, X.shape[1]):
            return False
        w = np.asarray(solution, dtype=float)
        objective = float(np.mean((y - X @ w) ** 2) / 2.0 + 0.1 * np.sum(np.abs(w)))
        from sklearn.linear_model import Lasso
        reference = Lasso(alpha=0.1, fit_intercept=False).fit(X, y).coef_
        reference_objective = float(np.mean((y - X @ reference) ** 2) / 2.0 + 0.1 * np.sum(np.abs(reference)))
        return objective <= reference_objective + 1e-5
    except Exception:
        return False
