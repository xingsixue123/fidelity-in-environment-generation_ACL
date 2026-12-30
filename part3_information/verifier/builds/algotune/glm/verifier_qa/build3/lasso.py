import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        target = np.asarray(problem["y"], dtype=float)
        if data.ndim != 2 or target.ndim != 1 or data.shape[0] != target.shape[0]:
            return False
        if isinstance(solution, np.ndarray):
            solution = solution.tolist()
        if not isinstance(solution, list) or len(solution) != data.shape[1]:
            return False
        coefficients = np.asarray(solution, dtype=float)
        if coefficients.shape != (data.shape[1],) or not np.all(np.isfinite(coefficients)):
            return False
        residual = target - data @ coefficients
        objective = float(np.dot(residual, residual) / (2 * len(target)) + 0.1 * np.linalg.norm(coefficients, ord=1))
        try:
            reference_coefficients = Lasso(alpha=0.1, fit_intercept=False).fit(data, target).coef_
        except Exception:
            reference_coefficients = np.zeros(data.shape[1])
        reference_residual = target - data @ reference_coefficients
        reference_objective = float(np.dot(reference_residual, reference_residual) / (2 * len(target)) + 0.1 * np.linalg.norm(reference_coefficients, ord=1))
        return objective <= reference_objective + 1e-5
    except Exception:
        return False
