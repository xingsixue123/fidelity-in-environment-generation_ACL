"""Validator for the minimum_volume_ellipsoid task.

Checks on the submitted (objective_value, X, Y):
  * X is d x d, symmetric (relative 1e-7) and positive definite; Y has length d; everything finite;
  * covering: rho = max_i ||X a_i + Y|| <= 1 + 1e-6;
  * objective_value matches -log det X (absolute 1e-6 * (1 + |f|));
  * optimality: f_adj = -log det X + d * max(0, log rho) (the objective of the exactly-feasible ellipsoid obtained
    by scaling X, Y by 1/rho) must satisfy f_adj <= LB + 1e-6 * (1 + |LB|), where LB is a certified lower bound on
    the optimum from Lagrangian duality: for any weights u in the simplex,
        OPT >= 1/2 * (d log d + log det Sigma(u)),   Sigma(u) = sum_i u_i (a_i - c)(a_i - c)^T,  c = sum_i u_i a_i;
    u is obtained by solving the dual (max log det) with CVXPY/Clarabel.  Any optimal (X, Y) - e.g. X or -X
    conventions are excluded since X must be positive definite - is accepted.
"""
import logging
import math

import numpy as np

FEAS_TOL = 1e-6
SYM_RTOL = 1e-7
OPT_TOL = 1e-6


def _lb_from_weights(P, u):
    n, d = P.shape
    u = np.maximum(np.asarray(u, dtype=np.float64).ravel(), 0.0)
    if u.shape != (n,) or not np.all(np.isfinite(u)) or u.sum() <= 0:
        return None
    u = u / u.sum()
    c = P.T @ u
    S = (P.T * u) @ P - np.outer(c, c)
    S = 0.5 * (S + S.T)
    sign, ld = np.linalg.slogdet(S)
    if sign <= 0 or not np.isfinite(ld):
        return None
    return 0.5 * (d * math.log(d) + ld)


def _lower_bound(P):
    n, d = P.shape
    prev_disable = logging.root.manager.disable
    logging.disable(logging.WARNING)  # silence cvxpy's import-time solver warnings
    try:
        import cvxpy as cp
    finally:
        logging.disable(prev_disable)
    best = None
    for solver in ("CLARABEL", "SCS"):
        try:
            u = cp.Variable(n, nonneg=True)
            c = P.T @ u
            M = cp.bmat([[P.T @ cp.diag(u) @ P, cp.reshape(c, (d, 1), order="F")],
                         [cp.reshape(c, (1, d), order="F"), np.ones((1, 1))]])
            prob = cp.Problem(cp.Maximize(cp.log_det(M)), [cp.sum(u) == 1])
            prob.solve(solver=solver)
            if u.value is not None:
                lb = _lb_from_weights(P, u.value)
                if lb is not None and (best is None or lb > best):
                    best = lb
            if best is not None:
                break
        except Exception:
            continue
    return best


def _matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    try:
        arr = np.asarray(x)
        if arr.dtype == object or arr.dtype.kind not in "iuf":
            arr = np.asarray(x, dtype=np.float64)
        arr = np.asarray(arr, dtype=np.float64)
    except Exception:
        return None
    if arr.shape != shape or not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    if P.ndim != 2:
        return False
    n, d = P.shape
    if d == 0 or n == 0:
        return False
    if not isinstance(solution, dict) or "ellipsoid" not in solution or "objective_value" not in solution:
        return False
    ell = solution["ellipsoid"]
    if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
        return False
    X = _matrix(ell["X"], (d, d))
    Y = _matrix(np.asarray(ell["Y"], dtype=np.float64).ravel() if ell["Y"] is not None else None, (d,))
    if X is None or Y is None:
        return False
    ov = solution["objective_value"]
    if ov is None or isinstance(ov, (bool, np.bool_, str, bytes)):
        return False
    ov = float(ov)
    if not math.isfinite(ov):
        return False

    xs = max(float(np.max(np.abs(X))), 1e-300)
    if float(np.max(np.abs(X - X.T))) > SYM_RTOL * xs:
        return False
    Xs = 0.5 * (X + X.T)
    if float(np.min(np.linalg.eigvalsh(Xs))) <= 0.0:
        return False
    sign, logdet = np.linalg.slogdet(X)
    if sign <= 0 or not math.isfinite(logdet):
        return False
    f = -logdet
    if abs(ov - f) > 1e-6 * (1.0 + abs(f)):
        return False

    rho = float(np.max(np.linalg.norm(P @ X.T + Y, axis=1)))
    if not math.isfinite(rho) or rho > 1.0 + FEAS_TOL:
        return False
    f_adj = f + d * max(0.0, math.log(rho)) if rho > 0 else f

    lb = _lower_bound(P)
    if lb is None:
        return False
    return f_adj <= lb + OPT_TOL * (1.0 + abs(lb))
