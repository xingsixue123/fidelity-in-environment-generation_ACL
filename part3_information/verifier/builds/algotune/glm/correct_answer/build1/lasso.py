import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        design = np.asarray(problem["X"], dtype=float)
        target = np.asarray(problem["y"], dtype=float).ravel()
        if design.ndim != 2 or design.shape[0] != target.size or not np.all(np.isfinite(design)) or not np.all(np.isfinite(target)):
            return False
        coefficients = np.asarray(solution, dtype=float)
        if coefficients.shape != (design.shape[1],) or not np.all(np.isfinite(coefficients)):
            return False
        residual = target - design @ coefficients
        objective = float(np.dot(residual, residual) / (2.0 * len(target)) + 0.1 * np.abs(coefficients).sum())
        reference = Lasso(alpha=0.1, fit_intercept=False, max_iter=20000, tol=1e-10).fit(design, target)
        reference_objective = float(np.dot(target - design @ reference.coef_, target - design @ reference.coef_) / (2.0 * len(target)) + 0.1 * np.abs(reference.coef_).sum())
        return objective <= reference_objective + 1e-5 * max(1.0, abs(reference_objective))
    except Exception:
        return False
