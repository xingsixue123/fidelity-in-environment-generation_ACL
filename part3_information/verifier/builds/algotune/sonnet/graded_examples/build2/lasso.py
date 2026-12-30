import warnings

import numpy as np

_ALPHA = 0.1
_REL_TOL = 1e-5  # allowed relative sub-optimality of the objective


def _objective(X, y, w):
    m = X.shape[0]
    r = y - X @ w
    return 0.5 / m * float(r @ r) + _ALPHA * float(np.abs(w).sum())


def _reference_objective(X, y, w0):
    """Objective at a (numerically) exact minimiser, obtained with a very tight coordinate-descent solve
    (warm started at the candidate, which makes it cheap for good candidates)."""
    from sklearn import linear_model
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        clf = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False, tol=1e-11, max_iter=200000,
                                 warm_start=True)
        clf.coef_ = np.array(w0, dtype=float)
        clf.fit(X, y)
        w1 = np.asarray(clf.coef_, dtype=float)
        # also the plain default reference (cold start) as a second opinion
        clf2 = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False)
        clf2.fit(X, y)
        w2 = np.asarray(clf2.coef_, dtype=float)
    return min(_objective(X, y, w1), _objective(X, y, w2)), _objective(X, y, w2)


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=float)
        y = np.asarray(problem["y"], dtype=float).reshape(-1)
        if X.ndim != 2 or X.shape[0] != y.shape[0]:
            return False
        if solution is None or isinstance(solution, (dict, str, bytes)):
            return False
        a = np.asarray(solution)
        if a.dtype.kind not in "fiu":
            return False
        w = a.astype(float)
        if w.shape != (X.shape[1],) or not np.all(np.isfinite(w)):
            return False
        f = _objective(X, y, w)
        f_best, f_ref = _reference_objective(X, y, w)
        limit = max(f_best * (1.0 + _REL_TOL), f_ref * (1.0 + 1e-9)) + 1e-12
        return bool(f <= limit)
    except Exception:
        return False
