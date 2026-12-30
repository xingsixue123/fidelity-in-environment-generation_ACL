import numpy as np


def is_solution(problem, solution):
    try:
        x = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float).ravel()
        coefficients = np.asarray(solution, dtype=float)
        if coefficients.shape != (x.shape[1],) or not np.all(np.isfinite(coefficients)):
            return False
        objective = (
            0.5 / x.shape[0] * np.sum((y - x @ coefficients) ** 2)
            + 0.1 * np.abs(coefficients).sum()
        )
        from sklearn.linear_model import Lasso
        reference = Lasso(alpha=0.1, fit_intercept=False, tol=1e-7).fit(x, y)
        reference_objective = (
            0.5 / x.shape[0] * np.sum((y - x @ reference.coef_) ** 2)
            + 0.1 * np.abs(reference.coef_).sum()
        )
        return objective <= reference_objective + 1e-5 * max(1, abs(reference_objective))
    except Exception:
        return False

