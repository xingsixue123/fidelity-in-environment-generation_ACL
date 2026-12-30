import numpy as np
from sklearn import linear_model


def _objective(x, y, w):
    m = x.shape[0]
    residual = y - x @ w
    return float(np.sum(residual * residual) / (2.0 * m) + 0.1 * np.sum(np.abs(w)))


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        x = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float)
        if x.ndim != 2 or y.shape != (x.shape[0],) or x.shape[0] == 0:
            return False
        if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
            return False
        w = np.asarray(solution, dtype=float)
        if w.shape != (x.shape[1],) or not np.all(np.isfinite(w)):
            return False

        candidate = _objective(x, y, w)
        try:
            clf = linear_model.Lasso(alpha=0.1, fit_intercept=False)
            clf.fit(x, y)
            ref_w = np.asarray(clf.coef_, dtype=float)
        except Exception:
            ref_w = np.zeros(x.shape[1], dtype=float)
        reference = _objective(x, y, ref_w)
        if not np.isfinite(candidate) or not np.isfinite(reference):
            return False
        return bool(candidate <= reference + 1e-5)
    except Exception:
        return False
