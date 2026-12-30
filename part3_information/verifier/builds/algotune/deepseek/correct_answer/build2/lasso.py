import warnings

import numpy as np
from sklearn.linear_model import Lasso


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float).reshape(-1)
        if x.ndim != 2 or y.size != x.shape[0]:
            return False

        weights = np.asarray(solution, dtype=float).reshape(-1)
        if weights.size != x.shape[1] or not np.all(np.isfinite(weights)):
            return False

        achieved = 0.5 * float(np.mean((y - x @ weights) ** 2)) + 0.1 * float(np.sum(np.abs(weights)))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = Lasso(alpha=0.1, fit_intercept=False, max_iter=20000, tol=1e-10)
            model.fit(x, y)
        reference = 0.5 * float(np.mean((y - x @ model.coef_) ** 2)) + 0.1 * float(np.sum(np.abs(model.coef_)))
        if achieved > reference + 1e-4 * max(1.0, abs(reference)):
            return False
        return True
    except Exception:
        return False
