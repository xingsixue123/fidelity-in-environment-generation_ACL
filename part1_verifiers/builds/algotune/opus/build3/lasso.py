"""Validator for the lasso task.

Objective: f(w) = ||y - X w||^2 / (2 n) + alpha ||w||_1, alpha = 0.1, no intercept.
Accepted: a 1-D array-like of d finite floats with relative suboptimality
    f(w) <= f* (1 + 1e-6) + 1e-12 max(1, f(0)).
f* is obtained by running coordinate descent (sklearn Lasso, tol = 1e-10) warm-started from the candidate (or
from 0 if that is better); a candidate whose own duality gap already certifies the bound is accepted directly.
For reference: sklearn's default (tol=1e-4, the reference) reaches <= 1e-7 relative suboptimality on these
instances, tol=1e-3 ~1e-6..1e-5, tol=1e-2 ~1e-4; the solution for alpha = 0.11 is ~6e-4 suboptimal.
"""
import warnings

import numpy as np

ALPHA = 0.1
REL_TOL = 1e-6


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _objective(X, y, w):
    r = y - X @ w
    return 0.5 * float(r @ r) / X.shape[0] + ALPHA * float(np.sum(np.abs(w)))


def _gap(X, y, w):
    """Duality gap of w for f (our scaling), using the scaled residual as dual point."""
    n = X.shape[0]
    a = ALPHA * n
    R = y - X @ w
    dual_norm = float(np.max(np.abs(X.T @ R))) if X.shape[1] else 0.0
    s = a / dual_norm if dual_norm > a else 1.0
    g = 0.5 * float(R @ R) * (1.0 + s * s) + a * float(np.sum(np.abs(w))) - s * float(R @ y)
    return g / n


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    y = np.asarray(problem["y"], dtype=np.float64)
    if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0] or X.shape[0] == 0:
        return False
    n, d = X.shape
    w = _real_array(solution)
    if w is None or w.shape != (d,):
        return False
    fw = _objective(X, y, w)
    f0 = 0.5 * float(y @ y) / n
    abs_tol = 1e-12 * max(1.0, f0)
    if not np.isfinite(fw):
        return False
    # cheap certificate: the candidate's own duality gap already proves the bound
    g = _gap(X, y, w)
    if np.isfinite(g) and g <= REL_TOL * (fw - g) and fw - g > 0:
        return True
    if d == 0:
        return fw <= f0 + abs_tol
    # high-accuracy optimum by coordinate descent, warm-started from the better of candidate and 0
    from sklearn import linear_model
    start = w.copy() if fw <= f0 else np.zeros(d)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = linear_model.Lasso(alpha=ALPHA, fit_intercept=False, tol=1e-10, max_iter=100000,
                                   warm_start=True)
        model.coef_ = start
        model.fit(X, y)
    f_star = min(_objective(X, y, np.asarray(model.coef_, dtype=np.float64)), f0)
    return fw <= f_star * (1.0 + REL_TOL) + abs_tol
