"""Validator for the lasso task (numpy + scikit-learn reference).

Accept iff the objective (1/(2m))||y - Xw||^2 + 0.1 ||w||_1 of the returned w is <= the objective of a
sklearn Lasso(alpha=0.1, fit_intercept=False) reference + 1e-5 (absolute).  Coefficients are not compared.
If the reference fails, the zero vector is the reference.
"""
import warnings

import numpy as np

_ALPHA = 0.1


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _objective(X, y, w):
    r = y - X @ w
    return float(np.sum(r * r) / (2.0 * X.shape[0]) + _ALPHA * np.sum(np.abs(w)))


def _check(problem, solution):
    X = np.array(problem['X'], dtype=np.float64)
    y = np.array(problem['y'], dtype=np.float64)
    if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0] or X.shape[0] == 0:
        return False
    d = X.shape[1]
    if not _seq(solution):
        return False
    w = np.asarray(solution)
    if w.dtype.kind not in 'fiu' or w.shape != (d,):
        return False
    w = w.astype(np.float64)
    if not np.all(np.isfinite(w)):
        return False
    obj = _objective(X, y, w)
    if not np.isfinite(obj):
        return False
    try:
        from sklearn import linear_model
        clf = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False)
        clf.fit(X, y)
        wr = np.asarray(clf.coef_, dtype=np.float64)
        if wr.shape != (d,) or not np.all(np.isfinite(wr)):
            raise ValueError('bad reference')
    except Exception:
        wr = np.zeros(d)
    return obj <= _objective(X, y, wr) + 1e-5


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
