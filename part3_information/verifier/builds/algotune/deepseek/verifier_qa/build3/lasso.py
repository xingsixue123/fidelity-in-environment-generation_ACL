import numpy as np
from sklearn import linear_model


def _objective(X, y, w):
    m = X.shape[0]
    residual = y - X @ w
    return float(np.sum(residual * residual) / (2.0 * m) + 0.1 * np.sum(np.abs(w)))


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem['X'], dtype=float)
        y = np.asarray(problem['y'], dtype=float)
        if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
            return False
        m, d = X.shape
        if m == 0:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(y))):
            return False

        w = np.asarray(solution, dtype=float)
        if w.ndim != 1 or w.shape[0] != d:
            return False
        if not np.all(np.isfinite(w)):
            return False

        obj = _objective(X, y, w)

        try:
            clf = linear_model.Lasso(alpha=0.1, fit_intercept=False)
            clf.fit(X, y)
            ref_w = np.asarray(clf.coef_, dtype=float)
            ref_obj = _objective(X, y, ref_w)
        except Exception:
            ref_obj = _objective(X, y, np.zeros(d, dtype=float))

        return obj <= ref_obj + 1e-5
    except Exception:
        return False
