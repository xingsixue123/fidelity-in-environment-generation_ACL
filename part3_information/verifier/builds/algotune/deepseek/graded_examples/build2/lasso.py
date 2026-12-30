import numpy as np
from sklearn import linear_model


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        y = np.asarray(problem['y'], dtype=float).reshape(-1)
        if X.ndim != 2 or X.shape[0] != y.size:
            return False
        d = X.shape[1]
        w = np.asarray(solution, dtype=float).reshape(-1)
        if w.shape != (d,) or not np.all(np.isfinite(w)):
            return False

        n = X.shape[0]
        alpha = 0.1
        obj = float((1.0 / (2.0 * n)) * np.sum((y - X @ w) ** 2) + alpha * np.sum(np.abs(w)))

        clf = linear_model.Lasso(alpha=alpha, fit_intercept=False)
        clf.fit(X, y)
        wref = np.asarray(clf.coef_, dtype=float)
        ref = float((1.0 / (2.0 * n)) * np.sum((y - X @ wref) ** 2) + alpha * np.sum(np.abs(wref)))

        return obj <= ref + 1e-5 * (1.0 + abs(ref))
    except Exception:
        return False
