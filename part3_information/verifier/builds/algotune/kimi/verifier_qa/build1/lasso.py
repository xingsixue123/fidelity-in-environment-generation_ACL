import numpy as np
from sklearn import linear_model


def _objective(x, y, w):
    residual = y - x @ w
    return float(np.dot(residual, residual) / (2.0 * len(y)) + 0.1 * np.sum(np.abs(w)))


def is_solution(problem, solution) -> bool:
    try:
        x = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        if type(solution) is not np.ndarray and not isinstance(solution, (list, tuple)):
            return False
        w = np.asarray(solution, dtype=float)
        if x.ndim != 2 or y.shape != (x.shape[0],) or w.shape != (x.shape[1],):
            return False
        if not np.all(np.isfinite(w)):
            return False
        try:
            model = linear_model.Lasso(alpha=0.1, fit_intercept=False)
            model.fit(x, y)
            reference = np.asarray(model.coef_, dtype=float)
        except Exception:
            reference = np.zeros(x.shape[1])
        return bool(_objective(x, y, w) <= _objective(x, y, reference) + 1e-5)
    except Exception:
        return False
