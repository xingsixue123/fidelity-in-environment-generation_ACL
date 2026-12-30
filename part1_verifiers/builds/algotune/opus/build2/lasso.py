"""Validator for the lasso task.

Solution: w (length d) minimising (1/(2n))||y - Xw||^2 + alpha ||w||_1 with alpha = 0.1.
Optimality is certified with the same duality gap that sklearn's coordinate descent uses as its
stopping rule (unnormalised gap <= tol * ||y||^2 with tol = 1e-4, sklearn's default), so a solution is
accepted iff it is at least as well converged as sklearn's own stopping criterion requires.  As a
fallback (e.g. sklearn hitting max_iter on a hard instance) a solution whose objective is no worse than
the reference's (sklearn Lasso) objective is also accepted.
"""
import numbers

import numpy as np

ALPHA = 0.1
GAP_TOL = 1e-4          # sklearn Lasso default tol


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    try:
        a = np.asarray(x)
    except Exception:
        return None
    kind = a.dtype.kind
    if kind in "iuf":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, (numbers.Real, np.integer, np.floating)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _objective(X, y, w):
    n = X.shape[0]
    r = y - X @ w
    return float(r @ r) / (2.0 * n) + ALPHA * float(np.abs(w).sum())


def _duality_gap(X, y, w):
    """Unnormalised duality gap exactly as in sklearn's enet_coordinate_descent (l2_reg = 0)."""
    n = X.shape[0]
    l1_reg = ALPHA * n
    R = y - X @ w
    XtA = X.T @ R
    dual_norm_XtA = float(np.max(np.abs(XtA))) if XtA.size else 0.0
    R_norm2 = float(R @ R)
    if dual_norm_XtA > l1_reg:
        const = l1_reg / dual_norm_XtA
        A_norm2 = R_norm2 * const ** 2
        gap = 0.5 * (R_norm2 + A_norm2)
    else:
        const = 1.0
        gap = R_norm2
    gap += l1_reg * float(np.abs(w).sum()) - const * float(R @ y)
    return gap


def _reference(X, y):
    from sklearn import linear_model
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        clf = linear_model.Lasso(alpha=ALPHA, fit_intercept=False)
        clf.fit(X, y)
    return np.asarray(clf.coef_, dtype=np.float64).ravel()


def _check(problem, solution):
    X = _real_array(problem["X"])
    y = _real_array(problem["y"])
    if X is None or y is None or X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
        return False
    n, d = X.shape
    w = _real_array(solution)
    if w is None or w.shape != (d,) or not np.all(np.isfinite(w)):
        return False
    if n == 0:
        return True

    yy = float(y @ y)
    gap = _duality_gap(X, y, w)
    if np.isfinite(gap) and gap <= GAP_TOL * yy + 1e-12 * max(yy, 1.0):
        return True

    # fallback: at least as good as the reference solution's objective
    w_ref = _reference(X, y)
    f = _objective(X, y, w)
    f_ref = _objective(X, y, w_ref)
    return bool(f <= f_ref + 1e-9 * max(1.0, abs(f_ref)))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
