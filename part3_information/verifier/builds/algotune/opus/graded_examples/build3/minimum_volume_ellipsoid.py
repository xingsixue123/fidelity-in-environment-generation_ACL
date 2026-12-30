"""Validator for minimum_volume_ellipsoid.

Accepted iff objective_value is a finite real number, ellipsoid.X is a finite symmetric (to 1e-8 relative) positive
definite d x d matrix, ellipsoid.Y a finite d-vector, every point satisfies ||X a_i + Y|| <= 1 + 1e-6, the reported
objective equals -log det X (to 1e-6 relative), and -log det X <= f_ref + 1e-6 * max(1, |f_ref|) where f_ref is the
optimal value from the reference CVXPY/CLARABEL model.
"""
import math

import numpy as np

_FEAS_TOL = 1e-6
_OBJ_TOL = 1e-6


def _reference_value(points):
    import cvxpy as cp
    n, d = points.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    cons = [cp.SOC(1, X @ points[i] + Y) for i in range(n)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    try:
        prob.solve(solver=cp.CLARABEL, verbose=False)
    except Exception:
        return None
    if prob.status not in ("optimal", "optimal_inaccurate") or prob.value is None:
        return None
    return float(prob.value)


def _check(problem, solution):
    points = np.asarray(problem["points"], dtype=np.float64)
    if points.ndim != 2:
        return False
    n, d = points.shape
    if not isinstance(solution, dict) or "objective_value" not in solution or "ellipsoid" not in solution:
        return False
    ell = solution["ellipsoid"]
    if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
        return False
    obj = solution["objective_value"]
    if isinstance(obj, (bool, np.bool_, str, bytes)) or obj is None:
        return False
    obj = np.asarray(obj)
    if obj.dtype == object or obj.dtype.kind not in "iuf" or obj.size != 1:
        return False
    obj = float(obj.reshape(-1)[0])
    if not math.isfinite(obj):
        return False
    X, Y = ell["X"], ell["Y"]
    if any(isinstance(v, (str, bytes, dict)) or v is None for v in (X, Y)):
        return False
    X = np.asarray(X)
    Y = np.asarray(Y)
    if X.dtype == object or Y.dtype == object or X.dtype.kind not in "iuf" or Y.dtype.kind not in "iuf":
        return False
    X = X.astype(np.float64)
    Y = Y.astype(np.float64)
    if X.shape != (d, d) or Y.shape != (d,):
        return False
    if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y))):
        return False
    xmax = max(float(np.max(np.abs(X))), 1e-300)
    if np.max(np.abs(X - X.T)) > 1e-8 * xmax:
        return False
    Xs = (X + X.T) / 2.0
    if np.linalg.eigvalsh(Xs).min() <= 0:
        return False
    sign, logdet = np.linalg.slogdet(Xs)
    if sign <= 0:
        return False
    true_obj = -float(logdet)
    if np.max(np.linalg.norm(points @ Xs.T + Y, axis=1)) > 1.0 + _FEAS_TOL:
        return False
    if abs(obj - true_obj) > _OBJ_TOL * max(1.0, abs(true_obj)):
        return False
    ref = _reference_value(points)
    if ref is None:
        return False
    return bool(true_obj <= ref + _OBJ_TOL * max(1.0, abs(ref)))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
