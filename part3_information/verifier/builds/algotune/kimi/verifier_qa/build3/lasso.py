import numpy as np
from sklearn.linear_model import Lasso


def _objective(X, y, w):
    residual = y - X @ w
    return float(np.sum(residual ** 2) / (2 * len(y)) + 0.1 * np.sum(np.abs(w)))


def _check(problem, solution):
    X = np.asarray(problem['X'], dtype=float)
    y = np.asarray(problem['y'], dtype=float)
    if X.ndim != 2 or y.shape != (X.shape[0],) or len(y) == 0:
        return False
    if not np.all(np.isfinite(X)) or not np.all(np.isfinite(y)):
        return False
    w = np.asarray(solution, dtype=float)
    if w.shape != (X.shape[1],) or not np.all(np.isfinite(w)):
        return False
    try:
        model = Lasso(alpha=0.1, fit_intercept=False)
        model.fit(X, y)
        reference = np.asarray(model.coef_, dtype=float)
    except BaseException:
        reference = np.zeros(X.shape[1], dtype=float)
    return bool(_objective(X, y, w) <= _objective(X, y, reference) + 1e-5)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:
        return False
