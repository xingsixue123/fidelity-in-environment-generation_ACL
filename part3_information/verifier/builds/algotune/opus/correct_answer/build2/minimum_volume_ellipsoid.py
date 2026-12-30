"""Validator for the minimum_volume_ellipsoid task:  min -log det X  s.t. ||X a_i + Y|| <= 1,  X symmetric PD.

Checks on the submission {"objective_value": f, "ellipsoid": {"X": X, "Y": Y}}:
  * X is d x d, finite, symmetric (||X - X^T||_F <= 1e-8 ||X||_F) and positive definite; Y has length d;
  * feasibility: max_i ||X a_i + Y|| <= 1 + 1e-6;
  * optimality: after rescaling (X, Y) by 1/max(1, max_i ||X a_i + Y||) to make it exactly feasible, its objective
    -log det X is <= f_opt + 1e-6 * max(1, |f_opt|), where f_opt is obtained by solving the problem with
    CLARABEL (as the reference does; its error is ~1e-8 relative);
  * the reported objective_value equals -log det X of the submitted X within 1e-6 * max(1, |f|).
"""
import numbers
import warnings

import numpy as np
import cvxpy as cp

_FEAS_TOL = 1e-6
_OPT_RTOL = 1e-6
_OBJ_RTOL = 1e-6
_SYM_TOL = 1e-8


def _as_real_array(x):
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
    if not np.all(np.isfinite(a)):
        return None
    return a


def _neg_logdet(X):
    sign, ld = np.linalg.slogdet(X)
    if sign <= 0:
        return None
    return -float(ld)


def _optimal_value(P):
    n, d = P.shape
    best = None
    for form in (0, 1):
        try:
            X = cp.Variable((d, d), symmetric=True)
            Y = cp.Variable(d)
            if form == 0:
                cons = [cp.SOC(np.ones(n), (P @ X + Y[None, :]).T, axis=0)]
            else:
                cons = [cp.SOC(1, X @ P[i] + Y) for i in range(n)]
            prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                prob.solve(solver=cp.CLARABEL)
            if X.value is None or Y.value is None:
                continue
            Xv = 0.5 * (X.value + X.value.T)
            f = _neg_logdet(Xv)
            if f is None:
                continue
            m = float(np.max(np.linalg.norm(P @ Xv + Y.value[None, :], axis=1)))
            val = f + d * np.log(max(m, 1.0))          # exactly feasible upper bound on the optimum
            best = val if best is None else min(best, val)
            if prob.status == cp.OPTIMAL:
                break
        except Exception:
            continue
    return best


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    if P.ndim != 2:
        return False
    n, d = P.shape
    if not isinstance(solution, dict) or "ellipsoid" not in solution or "objective_value" not in solution:
        return False
    ell = solution["ellipsoid"]
    if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
        return False
    X = _as_real_array(ell["X"])
    Y = _as_real_array(ell["Y"])
    if X is None or Y is None or X.shape != (d, d) or Y.shape != (d,):
        return False
    ov = solution["objective_value"]
    if isinstance(ov, (bool, np.bool_)) or not isinstance(ov, numbers.Real):
        ov_arr = _as_real_array(ov)
        if ov_arr is None or ov_arr.size != 1:
            return False
        ov = float(ov_arr.ravel()[0])
    ov = float(ov)
    if not np.isfinite(ov):
        return False

    normX = np.linalg.norm(X)
    if normX == 0.0 or np.linalg.norm(X - X.T) > _SYM_TOL * normX:
        return False
    Xs = 0.5 * (X + X.T)
    if np.linalg.eigvalsh(Xs)[0] <= 0.0:
        return False
    f = _neg_logdet(Xs)
    if f is None:
        return False
    if abs(ov - f) > _OBJ_RTOL * max(1.0, abs(f)):
        return False
    m = float(np.max(np.linalg.norm(P @ Xs + Y[None, :], axis=1))) if n else 0.0
    if m > 1.0 + _FEAS_TOL:
        return False
    f_feas = f + d * np.log(max(m, 1.0))

    f_opt = _optimal_value(P)
    if f_opt is None:
        return False
    return bool(f_feas <= f_opt + _OPT_RTOL * max(1.0, abs(f_opt)))
