import numpy as np
from sklearn import linear_model


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        labels = np.asarray(problem["y"], dtype=float)
        coefficients = np.asarray(solution, dtype=float)
        if data.ndim != 2 or labels.shape != (data.shape[0],) or coefficients.shape != (data.shape[1],):
            return False
        if not all(np.all(np.isfinite(array)) for array in (data, labels, coefficients)):
            return False
        model = linear_model.Lasso(alpha=0.1, fit_intercept=False)
        model.fit(data, labels)
        samples = data.shape[0]

        def objective(values):
            residual = labels - data @ values
            return float(residual @ residual / (2.0 * samples) + 0.1 * np.sum(np.abs(values)))

        reference_objective = objective(model.coef_)
        candidate_objective = objective(coefficients)
        return bool(candidate_objective <= reference_objective + 2e-6 * max(1.0, abs(reference_objective)))
    except Exception:
        return False
