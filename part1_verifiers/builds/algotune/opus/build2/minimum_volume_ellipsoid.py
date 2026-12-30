"""Validator for the minimum_volume_ellipsoid task.

Solution: {"objective_value": float, "ellipsoid": {"X": d x d symmetric PD matrix, "Y": d-vector}}
describing {v : ||X v + Y|| <= 1}.  Accepted iff
  * X is finite, symmetric (||X - X^T||_F <= 1e-6 ||X||_F; the symmetric part is used) and positive
    definite, Y finite,
  * the ellipsoid covers every point: r = max_i ||X a_i + Y|| <= 1 + 1e-6,
  * the reported objective_value equals -log det X (|diff| <= 1e-6 * (1 + |f|)), and
  * the volume is optimal: the "repaired" objective  -log det X + d * log(max(r, 1))  (the objective of the
    exactly feasible ellipsoid (X/r, Y/r)) is <= f_ref + 1e-6 * (1 + |f_ref|), where f_ref is the repaired
    objective of the reference solution (CVXPY + CLARABEL, accurate to ~1e-8 relative).  The repair makes
    slightly infeasible answers pay for their violation, so constraint slack cannot be traded for volume.
"""
import numbers

import numpy as np

SYM_RTOL = 1e-6
FEAS_TOL = 1e-6
OBJ_REPORT_RTOL = 1e-6
OPT_RTOL = 1e-6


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


def _repaired_objective(P, X, Y):
    """Return (repaired objective, -logdet X, r) or None if X is not symmetric positive definite."""
    Xs = 0.5 * (X + X.T)
    w = np.linalg.eigvalsh(Xs)
    if not np.all(np.isfinite(w)) or w.min() <= 0:
        return None
    f = -float(np.sum(np.log(w)))
    r = float(np.max(np.linalg.norm(P @ Xs.T + Y[None, :], axis=1))) if P.shape[0] else 0.0
    d = Xs.shape[0]
    return f + d * np.log(max(r, 1.0)), f, r


def _reference(P):
    import cvxpy as cp
    n, d = P.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    cons = [cp.SOC(1, X @ P[i] + Y) for i in range(n)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    for solver, opts in ((cp.CLARABEL, {}), (cp.SCS, {"eps_abs": 1e-9, "eps_rel": 1e-9, "max_iters": 200000})):
        try:
            prob.solve(solver=solver, verbose=False, **opts)
        except Exception:
            continue
        if prob.status in ("optimal", "optimal_inaccurate") and X.value is not None and Y.value is not None:
            return np.asarray(X.value, dtype=np.float64), np.asarray(Y.value, dtype=np.float64)
    return None


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    if P.ndim != 2 or P.shape[1] < 1 or not np.all(np.isfinite(P)):
        return False
    n, d = P.shape
    if not isinstance(solution, dict) or "ellipsoid" not in solution or "objective_value" not in solution:
        return False
    ell = solution["ellipsoid"]
    if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
        return False
    X = _real_array(ell["X"])
    Y = _real_array(ell["Y"])
    if X is None or Y is None or X.shape != (d, d) or Y.shape != (d,):
        return False
    if not (np.all(np.isfinite(X)) and np.all(np.isfinite(Y))):
        return False
    if np.linalg.norm(X - X.T) > SYM_RTOL * np.linalg.norm(X):
        return False
    res = _repaired_objective(P, X, Y)
    if res is None:
        return False
    f_rep, f, r = res
    if not (r <= 1.0 + FEAS_TOL):
        return False

    rep = solution["objective_value"]
    if isinstance(rep, (bool, np.bool_)):
        return False
    rep_arr = _real_array(rep)
    if rep_arr is None or rep_arr.size != 1:
        return False
    rep = float(rep_arr.reshape(()))
    if not np.isfinite(rep) or abs(rep - f) > OBJ_REPORT_RTOL * (1.0 + abs(f)):
        return False

    ref = _reference(P)
    if ref is None:
        return False
    ref_res = _repaired_objective(P, ref[0], ref[1])
    if ref_res is None:
        return False
    f_ref = ref_res[0]
    return bool(f_rep <= f_ref + OPT_RTOL * (1.0 + abs(f_ref)))


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
