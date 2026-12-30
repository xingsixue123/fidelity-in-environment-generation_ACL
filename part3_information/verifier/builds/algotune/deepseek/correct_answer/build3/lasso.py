import numpy as np
from sklearn.linear_model import Lasso


def _objective(X, y, w, alpha=0.1):
    n = X.shape[0]
    r = y - X @ w
    return float(0.5 * (r @ r) / n + alpha * np.abs(w).sum())


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem['X'], dtype=float)
        y = np.asarray(problem['y'], dtype=float).ravel()
        if X.ndim != 2 or y.size != X.shape[0]:
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(y))):
            return False
        w = np.asarray(solution, dtype=float).ravel()
        if w.size != X.shape[1] or not np.all(np.isfinite(w)):
            return False
        obj = _objective(X, y, w)
        clf = Lasso(alpha=0.1, fit_intercept=False, tol=1e-9,
                    max_iter=200000, selection='cyclic')
        clf.fit(X, y)
        ref = _objective(X, y, clf.coef_)
        return obj <= ref + 1e-5 * (1.0 + abs(ref))
    except Exception:
        return False
