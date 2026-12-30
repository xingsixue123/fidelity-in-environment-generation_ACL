import numpy as np

_ALPHA = 0.1
_REL_TOL = 1e-5   # allowed relative objective sub-optimality


def _objective(X, y, w):
    r = y - X @ w
    return float(r @ r) / (2.0 * len(y)) + _ALPHA * float(np.abs(w).sum())


def _reference_weights(X, y):
    from sklearn import linear_model
    clf = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False)
    clf.fit(X, y)
    return np.asarray(clf.coef_, dtype=np.float64)


def _as_vector(v, d):
    if v is None or isinstance(v, (str, bytes, dict, set)):
        return None
    if isinstance(v, np.ndarray):
        arr = v
    elif isinstance(v, (list, tuple)):
        for e in v:
            if isinstance(e, (bool, np.bool_)) or e is None or isinstance(e, (str, bytes, list, tuple, dict)):
                return None
        arr = np.asarray(v)
    else:
        return None
    if arr.ndim != 1 or arr.shape[0] != d or arr.dtype.kind not in 'fiu':
        return None
    return arr.astype(np.float64)


def is_solution(problem, solution):
    try:
        X = np.asarray(problem['X'], dtype=np.float64)
        y = np.asarray(problem['y'], dtype=np.float64).reshape(-1)
        if X.ndim != 2 or X.shape[0] != y.shape[0]:
            return False
        d = X.shape[1]
        w = _as_vector(solution, d)
        if w is None or not np.all(np.isfinite(w)):
            return False
        f_sol = _objective(X, y, w)
        if not np.isfinite(f_sol):
            return False
        # Optimal value: the sklearn reference is within ~1e-8 (relative) of the optimum, so use it as the
        # yardstick (the validated solution may be better than the reference, never meaningfully worse).
        w_ref = _reference_weights(X, y)
        f_ref = _objective(X, y, w_ref)
        # Also accept anything that is no worse than the trivial bound? (no) -- only the optimum counts.
        return bool(f_sol <= f_ref * (1.0 + _REL_TOL) + 1e-12)
    except Exception:
        return False
