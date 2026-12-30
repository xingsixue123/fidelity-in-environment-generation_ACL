import numpy as np
from sklearn import linear_model


def _objective(matrix, target, coefficients):
    residual = target - matrix @ coefficients
    return float(np.dot(residual, residual) / (2.0 * len(target)) + 0.1 * np.sum(np.abs(coefficients)))


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (list, tuple)) and type(solution) is not np.ndarray:
            return False
        array = np.asarray(solution)
        matrix = np.asarray(problem["X"], dtype=float)
        target = np.asarray(problem["y"], dtype=float)
        if matrix.ndim != 2 or target.shape != (matrix.shape[0],) or array.shape != (matrix.shape[1],) or array.dtype.kind not in "biuf":
            return False
        coefficients = np.asarray(array, dtype=float)
        if not np.all(np.isfinite(coefficients)):
            return False
        candidate_objective = _objective(matrix, target, coefficients)
        try:
            model = linear_model.Lasso(alpha=0.1, fit_intercept=False)
            model.fit(matrix, target)
            reference = np.asarray(model.coef_, dtype=float)
        except Exception:
            reference = np.zeros(matrix.shape[1], dtype=float)
        reference_objective = _objective(matrix, target, reference)
        return bool(np.isfinite(candidate_objective) and candidate_objective <= reference_objective + 1e-5)
    except Exception:
        return False
