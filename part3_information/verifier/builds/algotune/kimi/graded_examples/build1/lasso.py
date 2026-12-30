import numpy as np
from sklearn import linear_model


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        coefficients = np.asarray(solution, dtype=float)
        if x.ndim != 2 or y.shape != (x.shape[0],) or coefficients.shape != (x.shape[1],):
            return False
        if not np.all(np.isfinite(coefficients)):
            return False
        model = linear_model.Lasso(alpha=0.1, fit_intercept=False)
        model.fit(x, y)
        reference = model.coef_
        def objective(w):
            return float(np.sum((y - x @ w) ** 2) / (2.0 * len(y)) + 0.1 * np.sum(np.abs(w)))
        candidate_value = objective(coefficients)
        reference_value = objective(reference)
        return bool(candidate_value <= reference_value + 1e-6 * max(1.0, abs(reference_value)))
    except Exception:
        return False
