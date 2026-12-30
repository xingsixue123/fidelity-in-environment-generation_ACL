"""Validator for lasso.

Objective f(w) = 1/(2m)||y - Xw||^2 + 0.1 ||w||_1 (no intercept).  w must be a finite vector of length d with
f(w) <= f_lower + 1e-5 * f(0), where f_lower is a rigorous lower bound on the optimum (dual feasible point built from a
tightly converged coordinate-descent solution).  The reference (sklearn Lasso, tol 1e-4) is ~1e-9 relative off, so it
passes; crude / truncated-iteration answers do not.
"""
import warnings

import numpy as np

_ALPHA = 0.1
_REL = 1e-5


def _vec(x, d):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USVc":
        raise ValueError
    a = a.astype(float)
    if a.shape != (d,) or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _obj(X, y, w):
    r = y - X @ w
    return 0.5 * float(r @ r) / len(y) + _ALPHA * float(np.abs(w).sum())


def _dual_lower_bound(X, y, w):
    """Value of the dual function at the dual-feasible point obtained by rescaling the residual of w."""
    m = len(y)
    r = y - X @ w
    dn = float(np.max(np.abs(X.T @ r))) if X.shape[1] else 0.0
    s = 1.0
    if dn > _ALPHA * m:
        s = _ALPHA * m / dn
    # dual: D(theta) = (1/(2m)) (||y||^2 - ||y - s r||^2),  theta = s*r feasible
    th = s * r
    diff = y - th
    return (float(y @ y) - float(diff @ diff)) / (2.0 * m)


def _check(problem, solution):
    from sklearn.linear_model import Lasso

    X = np.asarray(problem["X"], dtype=float)
    y = np.asarray(problem["y"], dtype=float).reshape(-1)
    if X.ndim != 2 or X.shape[0] != y.shape[0] or not np.all(np.isfinite(X)) or not np.all(np.isfinite(y)):
        return False
    m, d = X.shape
    w = _vec(solution, d)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ws = Lasso(alpha=_ALPHA, fit_intercept=False, tol=1e-12, max_iter=200000).fit(X, y).coef_
    lb = max(_dual_lower_bound(X, y, ws), 0.0)
    f0 = _obj(X, y, np.zeros(d))
    return _obj(X, y, w) <= lb + _REL * f0 + 1e-12


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):  # multi-threaded BLAS/LAPACK is pathologically slow for these sizes
            return bool(_check(problem, solution))
    except Exception:
        return False
