import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        data = np.asarray(problem["X"], dtype=float)
        target = np.asarray(problem["y"], dtype=float)
        weights = np.asarray(solution, dtype=float)
        if data.ndim != 2 or target.shape != (len(data),) or weights.shape != (data.shape[1],):
            return False
        if not all(np.all(np.isfinite(value)) for value in (data, target, weights)):
            return False
        count = len(data)
        candidate = float(np.sum((target - data @ weights) ** 2) / (2.0 * count) + 0.1 * np.sum(np.abs(weights)))
        model = Lasso(alpha=0.1, fit_intercept=False)
        model.fit(data, target)
        reference_weights = model.coef_
        reference = float(np.sum((target - data @ reference_weights) ** 2) / (2.0 * count) + 0.1 * np.sum(np.abs(reference_weights)))
        return bool(candidate <= reference + 2e-6 * max(1.0, abs(reference)))
    except BaseException:
        return False
