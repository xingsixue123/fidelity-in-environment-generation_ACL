"""Validator for the minimum_volume_ellipsoid task.

Checks on the answer {"objective_value": f, "ellipsoid": {"X": X, "Y": Y}}:
  * X is d x d, finite, symmetric (|X - X^T| <= 1e-8 * max|X|) and positive definite;
    Y has d finite entries;
  * covering: s = max_i ||X a_i + Y|| <= 1 + 1e-6;
  * optimality: after rescaling (X, Y) / max(s, 1) to make it exactly feasible, the
    objective -log det X + d log(max(s, 1)) is <= f* + 1e-6 * (1 + |f*|), where f* is
    the optimum computed with CVXPY/Clarabel (same model as the reference);
  * the reported objective_value equals -log det X within 1e-6 * (1 + |f|).
Any optimal (X, Y) is accepted (the optimum is unique up to the sign of (X, Y)).
"""
import numpy as np


def _real(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind not in "iuf":
        return None
    a = np.array(a0, dtype=np.float64)
    if a.shape != shape or not np.all(np.isfinite(a)):
        return None
    return a


def _optimum(P):
    import cvxpy as cp

    n, d = P.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable(d)
    cons = [cp.norm(P @ X + Y[None, :], axis=1) <= 1]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    try:
        prob.solve(solver=cp.CLARABEL)
    except Exception:
        prob.solve()
    if prob.status not in ("optimal", "optimal_inaccurate") or prob.value is None:
        return None
    return float(prob.value)


def _scalar(v):
    """A real number (Python/numpy scalar or 0-d/size-1 numeric array); None otherwise."""
    if v is None or isinstance(v, (bool, np.bool_, str, bytes)):
        return None
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v)
    a = np.asarray(v)
    if a.dtype.kind not in "iuf" or a.size != 1:
        return None
    return float(a.reshape(()))


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    if P.ndim != 2:
        return False
    n, d = P.shape
    if not isinstance(solution, dict):
        return False
    if "objective_value" not in solution or "ellipsoid" not in solution:
        return False
    ell = solution["ellipsoid"]
    if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
        return False
    X = _real(ell["X"], (d, d))
    Y = _real(ell["Y"], (d,))
    if X is None or Y is None:
        Y2 = _real(ell["Y"], (d, 1)) if X is not None else None
        if X is None or Y2 is None:
            return False
        Y = Y2.ravel()
    rep = _scalar(solution["objective_value"])
    if rep is None or not np.isfinite(rep):
        return False

    xmax = float(np.max(np.abs(X))) if X.size else 0.0
    if xmax == 0.0 or np.max(np.abs(X - X.T)) > 1e-8 * xmax:
        return False
    Xs = 0.5 * (X + X.T)
    ev = np.linalg.eigvalsh(Xs)
    if ev[0] <= 0:
        return False
    f = -float(np.sum(np.log(ev)))
    if abs(rep - f) > 1e-6 * (1.0 + abs(f)):
        return False

    s = float(np.max(np.linalg.norm(P @ Xs.T + Y[None, :], axis=1)))
    if not np.isfinite(s) or s > 1.0 + 1e-6:
        return False
    f_feas = f + d * np.log(max(s, 1.0))

    fstar = _optimum(P)
    if fstar is None:
        return False
    return f_feas <= fstar + 1e-6 * (1.0 + abs(fstar))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
