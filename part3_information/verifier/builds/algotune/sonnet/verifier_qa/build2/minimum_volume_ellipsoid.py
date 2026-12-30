"""Validator for the minimum_volume_ellipsoid task (numpy + cvxpy/CLARABEL reference).

Checks: X symmetric (rtol 1e-5, atol 1e-8) with eigenvalues >= -1e-8 and positive determinant; every point satisfies
||X a_i + Y||_2 <= 1 + 1e-8; the reported objective_value equals -log det X (rtol 1e-5, atol 1e-8); and that value is
within 1% of the CLARABEL reference objective (|obj - ref| <= 0.01 |ref| + 1e-8).  A failed reference rejects.
"""
import warnings

import numpy as np


def _seq(x):
    return isinstance(x, (list, tuple)) or type(x) is np.ndarray


def _real(x):
    if not _seq(x):
        return None
    a = np.asarray(x)
    if a.dtype.kind not in 'fiu':
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _scalar(v):
    if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.integer, np.floating)):
        return None
    v = float(v)
    return v if np.isfinite(v) else None


def _reference_objective(points):
    import cvxpy as cp
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    Z = X @ points.T + cp.reshape(Y, (d, 1), order='F') @ np.ones((1, n))
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), [cp.norm(Z, 2, axis=0) <= 1])
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ('optimal', 'optimal_inaccurate') or prob.value is None or not np.isfinite(prob.value):
        return None
    return float(prob.value)


def _check(problem, solution):
    pts = np.array(problem['points'], dtype=np.float64)
    if pts.ndim != 2 or pts.shape[0] == 0 or not np.all(np.isfinite(pts)):
        return False
    n, d = pts.shape
    if not isinstance(solution, dict):
        return False
    obj = _scalar(dict.get(solution, 'objective_value'))
    ell = dict.get(solution, 'ellipsoid')
    if obj is None or not isinstance(ell, dict):
        return False
    X = _real(dict.get(ell, 'X'))
    Y = _real(dict.get(ell, 'Y'))
    if X is None or Y is None or X.shape != (d, d) or Y.shape != (d,):
        return False
    if np.any(np.abs(X - X.T) > 1e-8 + 1e-5 * np.abs(X.T)):
        return False
    Xs = 0.5 * (X + X.T)
    if np.min(np.linalg.eigvalsh(Xs)) < -1e-8:
        return False
    sign, logdet = np.linalg.slogdet(X)
    if not (sign > 0 and np.isfinite(logdet)):
        return False
    calc = -float(logdet)
    if abs(obj - calc) > 1e-8 + 1e-5 * abs(calc):
        return False
    resid = np.linalg.norm(pts @ X.T + Y[None, :], axis=1)
    if np.any(resid > 1.0 + 1e-8):
        return False
    try:
        ref = _reference_objective(pts)
    except Exception:
        ref = None
    if ref is None:
        return False
    return abs(obj - ref) <= 0.01 * abs(ref) + 1e-8


def is_solution(problem, solution) -> bool:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with np.errstate(all='ignore'):
                return bool(_check(problem, solution))
    except Exception:
        return False
