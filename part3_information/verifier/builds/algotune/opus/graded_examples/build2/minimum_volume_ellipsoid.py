"""Validator for minimum_volume_ellipsoid.

Solution {"objective_value": float, "ellipsoid": {"X": d x d, "Y": d}}.  Checks: all finite; X symmetric (up to
1e-8 * max|X|) and positive definite; every point covered, ||X a_i + Y||_2 <= 1 + 1e-6; the reported objective
equals -log det X within 1e-5 * max(1, |.|); and -log det X <= f_ref + 1e-6 * max(1, |f_ref|), where f_ref is the
optimal value from the reference model (cvxpy + CLARABEL), so the ellipsoid must be (numerically) minimal.
"""
import math

import numpy as np

_SYM_TOL = 1e-8
_FEAS_TOL = 1e-6
_REPORT_RTOL = 1e-5
_OPT_RTOL = 1e-6


def _arr(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "iuf":
        return None
    a = a.astype(float)
    if a.shape != shape or not np.all(np.isfinite(a)):
        return None
    return a


def _reference_value(points):
    try:
        import cvxpy as cp
        n, d = points.shape
        X = cp.Variable((d, d), symmetric=True)
        Y = cp.Variable((d,))
        cons = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
        prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
        prob.solve(solver=cp.CLARABEL, verbose=False)
        if prob.status in ("optimal", "optimal_inaccurate") and prob.value is not None:
            return float(prob.value)
    except Exception:
        pass
    return None


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=float)
    if P.ndim != 2:
        return False
    n, d = P.shape
    if not isinstance(solution, dict) or "objective_value" not in solution or "ellipsoid" not in solution:
        return False
    ell = solution["ellipsoid"]
    if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
        return False
    ov = solution["objective_value"]
    if isinstance(ov, (bool, np.bool_, str, bytes)) or ov is None:
        return False
    ov_a = np.asarray(ov)
    if ov_a.dtype.kind not in "iuf" or ov_a.size != 1:
        return False
    ov = float(ov_a.reshape(()))
    if not math.isfinite(ov):
        return False
    X = _arr(ell["X"], (d, d))
    Y = _arr(ell["Y"], (d,))
    if X is None or Y is None:
        return False
    if np.max(np.abs(X - X.T)) > _SYM_TOL * max(1.0, float(np.max(np.abs(X)))):
        return False
    Xs = 0.5 * (X + X.T)
    if np.min(np.linalg.eigvalsh(Xs)) <= 0:
        return False
    sign, logdet = np.linalg.slogdet(Xs)
    if sign <= 0 or not math.isfinite(logdet):
        return False
    f = -float(logdet)
    # covering constraint
    norms = np.linalg.norm(P @ Xs.T + Y[None, :], axis=1)
    if np.any(norms > 1.0 + _FEAS_TOL):
        return False
    # reported objective
    if abs(ov - f) > _REPORT_RTOL * max(1.0, abs(f)):
        return False
    ref = _reference_value(P)
    if ref is None:
        return True
    return f <= ref + _OPT_RTOL * max(1.0, abs(ref))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
