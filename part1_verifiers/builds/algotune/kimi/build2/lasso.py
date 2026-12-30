import numpy as np
from sklearn import linear_model


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["X"], dtype=float)
        targets = np.asarray(problem["y"], dtype=float)
        coefficients = np.asarray(solution, dtype=float)
        if matrix.ndim != 2 or targets.shape != (matrix.shape[0],):
            return False
        if coefficients.shape != (matrix.shape[1],) or not np.all(np.isfinite(coefficients)):
            return False

        def objective(w):
            return float(
                np.sum((targets - matrix @ w) ** 2) / (2 * len(targets))
                + 0.1 * np.sum(np.abs(w))
            )

        model = linear_model.Lasso(alpha=0.1, fit_intercept=False)
        model.fit(matrix, targets)
        reference_value = objective(model.coef_)
        return objective(coefficients) <= reference_value + 1e-6 * max(1.0, reference_value)
    except BaseException:
        return False
