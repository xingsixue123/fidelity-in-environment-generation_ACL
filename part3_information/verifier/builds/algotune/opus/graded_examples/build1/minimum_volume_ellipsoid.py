"""Validator for minimum_volume_ellipsoid.

solution = {"objective_value": float, "ellipsoid": {"X": d x d, "Y": d}}. Accept iff
  * X, Y finite with the right shapes, X symmetric (max |X - X^T| <= 1e-6 * max(1, max|X|)) and
    positive definite,
  * all points are covered: max_i ||X a_i + Y|| <= 1 + 1e-6,
  * the reported objective equals -log det X within 1e-5 * max(1, |obj|),
  * the volume is optimal: -log det X + d * log(max(1, max_i ||X a_i + Y||)) (the objective after
    shrinking the ellipsoid to be exactly feasible) <= f_ref + 1e-5 * max(1, |f_ref|), where f_ref is
    the reference optimum (CVXPY + CLARABEL, as in the task's solve).
"""
import math
from numbers import Real

import numpy as np

_SYM_TOL = 1e-6
_FEAS_TOL = 1e-6
_OBJ_TOL = 1e-5
_OPT_TOL = 1e-5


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


def _arr(obj):
    if obj is None or isinstance(obj, (str, bytes, dict)):
        return None
    try:
        a = np.asarray(obj)
    except Exception:
        return None
    if a.dtype.kind not in "iuf":
        return None
    return a.astype(float)


def is_solution(problem, solution) -> bool:
    try:
        pts = np.asarray(problem["points"], dtype=float)
        if pts.ndim != 2:
            return False
        n, d = pts.shape
        if not isinstance(solution, dict) or "objective_value" not in solution or "ellipsoid" not in solution:
            return False
        ell = solution["ellipsoid"]
        if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
            return False
        rep = solution["objective_value"]
        if isinstance(rep, (bool, np.bool_)) or not isinstance(rep, (Real, np.integer, np.floating)):
            try:
                rep_a = np.asarray(rep, dtype=float)
                if rep_a.size != 1:
                    return False
                rep = float(rep_a.reshape(-1)[0])
            except Exception:
                return False
        rep = float(rep)
        if not math.isfinite(rep):
            return False
        X = _arr(ell["X"])
        Y = _arr(ell["Y"])
        if X is None or Y is None or X.shape != (d, d) or Y.shape != (d,):
            return False
        if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y))):
            return False
        if np.max(np.abs(X - X.T)) > _SYM_TOL * max(1.0, float(np.max(np.abs(X)))):
            return False
        Xs = 0.5 * (X + X.T)
        if np.linalg.eigvalsh(Xs).min() <= 0:
            return False
        sign, logdet = np.linalg.slogdet(Xs)
        if sign <= 0 or not np.isfinite(logdet):
            return False
        obj = -float(logdet)
        if abs(rep - obj) > _OBJ_TOL * max(1.0, abs(obj)):
            return False
        norms = np.linalg.norm(pts @ X.T + Y, axis=1)
        mx = float(np.max(norms)) if n else 0.0
        if mx > 1.0 + _FEAS_TOL:
            return False
        eff = obj + d * math.log(max(1.0, mx))
        ref = _reference_value(pts)
        if ref is None:
            return False
        return bool(eff <= ref + _OPT_TOL * max(1.0, abs(ref)))
    except Exception:
        return False
