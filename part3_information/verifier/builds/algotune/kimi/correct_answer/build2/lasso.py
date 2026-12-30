import numpy as np
from sklearn import linear_model


def is_solution(problem, solution) -> bool:
    try:
        if np.iscomplexobj(solution) or isinstance(solution, (str, bytes)):
            return False
        data = np.asarray(problem["X"], dtype=float)
        target = np.asarray(problem["y"], dtype=float).reshape(-1)
        coefficients = np.asarray(solution, dtype=float)
        if data.ndim != 2 or coefficients.shape != (data.shape[1],) or len(target) != len(data):
            return False
        if not np.all(np.isfinite(coefficients)):
            return False
        alpha = float(problem.get("alpha", 0.1))
        model = linear_model.Lasso(alpha=alpha, fit_intercept=False, tol=1e-10, max_iter=50000)
        model.fit(data, target)

        def objective(values):
            residual = target - data @ values
            return float(residual @ residual / (2.0 * len(data)) + alpha * np.abs(values).sum())

        candidate = objective(coefficients)
        optimum = objective(model.coef_)
        return candidate <= optimum + 1e-6 * max(1.0, optimum)
    except Exception:
        return False
