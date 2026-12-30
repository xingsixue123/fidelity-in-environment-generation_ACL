"""Validator for the minimum_volume_ellipsoid task.

Accepted: {"objective_value": v, "ellipsoid": {"X": X, "Y": Y}} with finite values such that
  * X is a d x d symmetric (max |X - X^T| <= 1e-9 max|X|) positive definite matrix, Y a d-vector,
  * every point is covered: max_i ||X a_i + Y||_2 <= 1 + 1e-6,
  * X is optimal: -log det X <= f* + 1e-6 max(1, |f*|),
  * the reported objective_value equals -log det X within 1e-6 max(1, |-log det X|).
Optimality is certified without a solver whenever possible: from the candidate's active points we fit KKT
multipliers lambda >= 0 (NNLS on sum_i lambda_i u_i u_i^T = I, sum_i lambda_i u_i = 0, u_i = X a_i + Y) and
evaluate the Lagrange dual  g(z) = log det(-sym(sum_i z_i a_i^T)) + d - sum_i ||z_i||  at the exactly
dual-feasible point z_i = -lambda_i (u_i - u_bar) (sum_i z_i = 0); g(z) <= f*, so -log det X - g(z) <= tol proves
optimality. If the certificate is not tight enough, f* is computed with CVXPY/CLARABEL (as the reference does).
"""
import numpy as np

SYM_TOL = 1e-9
FEAS_TOL = 1e-6
OBJ_TOL = 1e-6


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except BaseException:  # never raise, whatever a crafted solution object does
        return False


def _real_array(x):
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype.kind == "O":
        a = a.astype(np.float64)
    if a.dtype.kind not in "iuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _dual_bound(P, X, Y):
    """Lagrange dual lower bound on the optimal value built from the candidate (X, Y)."""
    from scipy.optimize import nnls
    n, d = P.shape
    U = P @ X + Y
    nu = np.linalg.norm(U, axis=1)
    act = np.nonzero(nu >= 1.0 - 1e-3)[0]
    if act.size == 0:
        return -np.inf
    iu = np.triu_indices(d)
    wts = np.where(iu[0] == iu[1], 1.0, np.sqrt(2.0))
    A = np.empty((iu[0].size + d, act.size))
    for col, i in enumerate(act):
        M = np.outer(U[i], U[i])
        A[:iu[0].size, col] = M[iu] * wts
        A[iu[0].size:, col] = U[i]
    b = np.concatenate([np.eye(d)[iu] * wts, np.zeros(d)])
    lam, _ = nnls(A, b, maxiter=max(100, 50 * act.size))
    L = np.zeros(n)
    L[act] = lam
    if not (L.sum() > 0):
        return -np.inf
    ubar = (L[:, None] * U).sum(axis=0) / L.sum()
    Z = -L[:, None] * (U - ubar)
    S = Z.T @ P
    S = (S + S.T) / 2.0
    sign, logdet = np.linalg.slogdet(-S)
    if sign <= 0 or not np.isfinite(logdet):
        return -np.inf
    return float(logdet + d - np.sum(np.linalg.norm(Z, axis=1)))


def _solve_reference(P):
    import cvxpy as cp
    n, d = P.shape
    X = cp.Variable((d, d), symmetric=True)
    Y = cp.Variable((d,))
    cons = [cp.SOC(np.ones(n), (P @ X + np.ones((n, 1)) @ cp.reshape(Y, (1, d), order="C")).T, axis=0)]
    prob = cp.Problem(cp.Minimize(-cp.log_det(X)), cons)
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if prob.status not in ("optimal", "optimal_inaccurate") or X.value is None:
        return None
    Xv = (X.value + X.value.T) / 2.0
    Yv = np.asarray(Y.value, dtype=np.float64)
    # make the reference exactly feasible before using its value as an upper bound on f*
    scale = float(np.max(np.linalg.norm(P @ Xv + Yv, axis=1)))
    if scale > 1.0:
        Xv = Xv / scale
        Yv = Yv / scale
    sign, logdet = np.linalg.slogdet(Xv)
    if sign <= 0:
        return None
    return -float(logdet)


def _check(problem, solution):
    P = np.asarray(problem["points"], dtype=np.float64)
    if P.ndim != 2:
        return False
    n, d = P.shape
    if d == 0:
        return False
    if not isinstance(solution, dict) or "objective_value" not in solution or "ellipsoid" not in solution:
        return False
    ell = solution["ellipsoid"]
    if not isinstance(ell, dict) or "X" not in ell or "Y" not in ell:
        return False
    X = _real_array(ell["X"])
    Y = _real_array(ell["Y"])
    if X is None or Y is None or X.shape != (d, d) or Y.shape != (d,):
        return False
    try:
        claimed = float(solution["objective_value"])
    except Exception:
        return False
    if not np.isfinite(claimed):
        return False
    if np.max(np.abs(X - X.T)) > SYM_TOL * max(float(np.max(np.abs(X))), 1e-300):
        return False
    X = (X + X.T) / 2.0
    np.linalg.cholesky(X)  # raises (-> False) if not positive definite
    sign, logdet = np.linalg.slogdet(X)
    if sign <= 0 or not np.isfinite(logdet):
        return False
    f = -float(logdet)
    if abs(claimed - f) > OBJ_TOL * max(1.0, abs(f)):
        return False
    if np.max(np.linalg.norm(P @ X + Y, axis=1)) > 1.0 + FEAS_TOL:
        return False
    lb = _dual_bound(P, X, Y)
    if np.isfinite(lb) and f - lb <= OBJ_TOL * max(1.0, abs(lb)):
        return True
    f_star = _solve_reference(P)
    if f_star is None:
        return False
    return f <= f_star + OBJ_TOL * max(1.0, abs(f_star))
