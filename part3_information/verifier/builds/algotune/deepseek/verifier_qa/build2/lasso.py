"""Validator for the lasso task."""
import numpy as np
from sklearn import linear_model


def _is_seq(x):
    return isinstance(x, (list, tuple, np.ndarray))


def _numeric_array(x):
    if not isinstance(x, (list, tuple, np.ndarray)):
        return None
    if isinstance(x, np.ndarray) and x.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        raw = np.asarray(x)
    except Exception:
        return None
    if raw.dtype.kind not in ('i', 'u', 'f'):
        return None
    try:
        return raw.astype(float, copy=False)
    except Exception:
        return None


def _objective(X, y, w):
    m = y.shape[0]
    resid = y - X @ w
    return float(np.dot(resid, resid) / (2.0 * m) + 0.1 * np.sum(np.abs(w)))


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict):
            return False
        X = np.asarray(problem['X'], dtype=float)
        y = np.asarray(problem['y'], dtype=float)
        if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0] or X.shape[0] == 0:
            return False
        if not np.all(np.isfinite(X)) or not np.all(np.isfinite(y)):
            return False
        d = X.shape[1]
        if not _is_seq(solution):
            return False
        w = _numeric_array(solution)
        if w is None or w.ndim != 1 or w.shape[0] != d or not np.all(np.isfinite(w)):
            return False
        obj_sol = _objective(X, y, w)
        try:
            clf = linear_model.Lasso(alpha=0.1, fit_intercept=False)
            clf.fit(X, y)
            obj_ref = _objective(X, y, np.asarray(clf.coef_, dtype=float))
        except Exception:
            obj_ref = _objective(X, y, np.zeros(d))
        return obj_sol <= obj_ref + 1e-5
    except Exception:
        return False
