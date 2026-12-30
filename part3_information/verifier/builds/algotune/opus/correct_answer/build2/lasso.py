"""Validator for the lasso task:  minimise  (1/(2n)) ||y - X w||^2 + 0.1 ||w||_1   (no intercept).

The submitted w (length d, finite) is accepted iff its objective P(w) is within 1e-6 * |P*| of the optimum P*.
P* is bracketed from below by dual objectives (residual-scaled dual points): first of the submission itself (if its
own duality gap is already <= 1e-6 * P(w) it is accepted without any solve), otherwise of a tightly converged
coordinate-descent solve (sklearn Lasso, tol = 1e-12, warm-started from the reference solve).
The reference (sklearn default tol = 1e-4) is typically 1e-8 relative from optimal, far inside that tolerance; as
a safety net an answer failing the fixed test is still accepted if it is within 10x the reference solve's own
suboptimality on the instance. Early-stopped, perturbed, wrong-alpha or least-squares coefficients are rejected.
"""
import numbers
import warnings

import numpy as np
from sklearn import linear_model

_ALPHA = 0.1
_REL_TOL = 1e-6
_REF_FACTOR = 10.0


def _as_vector(x, d):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "iuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if isinstance(e, (bool, np.bool_)) or not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if a.shape != (d,) or not np.all(np.isfinite(a)):
        return None
    return a


def _primal(X, y, w):
    r = y - X @ w
    return float(r @ r) / (2.0 * X.shape[0]) + _ALPHA * float(np.sum(np.abs(w)))


def _dual_lower_bound(X, y, w):
    """Dual objective at the dual-feasible point obtained by scaling the residual of w (a lower bound on P*)."""
    n = X.shape[0]
    r = y - X @ w
    lam = _ALPHA * n
    dn = float(np.max(np.abs(X.T @ r))) if X.shape[1] else 0.0
    s = 1.0 if dn <= lam else lam / dn
    nu = s * r
    # sklearn-scaled dual:  D'(nu) = 1/2 ||y||^2 - 1/2 ||y - nu||^2 ;  P = P'/n
    return (0.5 * float(y @ y) - 0.5 * float((y - nu) @ (y - nu))) / n


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    X = np.asarray(problem["X"], dtype=np.float64)
    y = np.asarray(problem["y"], dtype=np.float64)
    if X.ndim != 2 or y.ndim != 1 or X.shape[0] != y.shape[0]:
        return False
    d = X.shape[1]
    w = _as_vector(solution, d)
    if w is None:
        return False
    if d == 0 or X.shape[0] == 0:
        return True

    p_sub = _primal(X, y, w)
    # 1) the submission may certify itself: P(w) - P* <= P(w) - D(nu(w))  (duality gap at its own residual)
    lb_sub = _dual_lower_bound(X, y, w)
    if p_sub - lb_sub <= _REL_TOL * abs(p_sub):
        return True
    # 2) otherwise bracket P* with a tight coordinate-descent solve (tol 1e-12), warm-started from the reference
    #    solve (sklearn defaults); cost does not depend on the quality of the submission
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ref = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False).fit(X, y).coef_
        tight = linear_model.Lasso(alpha=_ALPHA, fit_intercept=False, tol=1e-12, max_iter=20000, warm_start=True)
        tight.coef_ = ref.copy()
        tight.fit(X, y)
    w_t = tight.coef_
    p_ref = _primal(X, y, ref)
    p_best = min(_primal(X, y, w_t), p_ref, p_sub)
    lb = min(max(lb_sub, _dual_lower_bound(X, y, w_t), _dual_lower_bound(X, y, ref)), p_best)
    allowed = max(_REL_TOL * abs(p_best), _REF_FACTOR * (p_ref - lb), 1e-12)
    return bool(p_sub <= lb + allowed)
