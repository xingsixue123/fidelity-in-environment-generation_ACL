import numpy as np
from sklearn import linear_model


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["X"], dtype=float)
        target = np.asarray(problem["y"], dtype=float)
        weights = np.asarray(solution, dtype=float)
        if matrix.ndim != 2 or target.shape != (matrix.shape[0],) or weights.shape != (matrix.shape[1],):
            return False
        if not all(np.all(np.isfinite(array)) for array in (matrix, target, weights)):
            return False

        def objective(coefficients):
            residual = target - matrix @ coefficients
            return float(residual @ residual / (2 * len(target)) + 0.1 * np.sum(np.abs(coefficients)))

        model = linear_model.Lasso(alpha=0.1, fit_intercept=False)
        model.fit(matrix, target)
        candidate_value = objective(weights)
        reference_value = objective(model.coef_)
        return bool(candidate_value <= reference_value + 1e-8 + 1e-7 * max(1.0, abs(reference_value)))
    except Exception:
        return False
