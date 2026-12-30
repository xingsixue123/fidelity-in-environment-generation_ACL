import numpy as np
from sklearn.linear_model import Lasso

from _validator_utils import finite_array, norm_based_atol, numeric_array


def is_solution(problem, solution) -> bool:
    try:
        X = finite_array(problem["X"])
        y = finite_array(problem["y"])
        if X is None or y is None or X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.size:
            return False
        coefficients = numeric_array(solution)
        if coefficients is None or coefficients.shape != (X.shape[1],) or not np.all(np.isfinite(coefficients)):
            return False
        residual = y - X @ coefficients
        objective = float(residual @ residual / (2.0 * y.size) + 0.1 * np.sum(np.abs(coefficients)))
        reference = Lasso(alpha=0.1, fit_intercept=False).fit(X, y)
        reference_objective = 0.5 / y.size * np.sum((y - reference.predict(X)) ** 2) + 0.1 * np.sum(np.abs(reference.coef_))
        return objective <= reference_objective + norm_based_atol(X)
    except Exception:
        return False

