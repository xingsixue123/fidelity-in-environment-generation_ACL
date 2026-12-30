import warnings
import numpy as np

_ALPHA = 0.1
_REL_TOL = 1e-5     # allowed relative sub-optimality of the objective
_ABS_TOL = 1e-9


def _objective(X, y, w):
    r = y - X @ w
    return float(r @ r) / (2.0 * X.shape[0]) + _ALPHA * float(np.sum(np.abs(w)))


def is_solution(problem, solution) -> bool:
    try:
        X = np.asarray(problem["X"], dtype=np.float64)
        y = np.asarray(problem["y"], dtype=np.float64).reshape(-1)
        if X.ndim != 2 or X.shape[0] != y.shape[0] or X.shape[0] == 0:
            return False
        n, d = X.shape
        if solution is None or isinstance(solution, (str, bytes, dict)):
            return False
        w_raw = np.asarray(solution)
        if w_raw.dtype.kind not in "iuf":
            return False
        w = w_raw.astype(np.float64)
        if w.shape != (d,) or not np.all(np.isfinite(w)):
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(y))):
            return False

        # (near-)exact optimum of the convex objective, computed by coordinate descent to a tight tolerance
        from sklearn.linear_model import Lasso
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            wstar = Lasso(alpha=_ALPHA, fit_intercept=False, tol=1e-13, max_iter=200000).fit(X, y).coef_
        pstar = _objective(X, y, np.asarray(wstar, dtype=np.float64))
        p = _objective(X, y, w)
        if not np.isfinite(p):
            return False
        # the objective of the true optimum can never exceed that of w; guard against an unconverged reference solve
        pstar = min(pstar, p)
        return bool(p <= pstar + _REL_TOL * abs(pstar) + _ABS_TOL)
    except Exception:
        return False
