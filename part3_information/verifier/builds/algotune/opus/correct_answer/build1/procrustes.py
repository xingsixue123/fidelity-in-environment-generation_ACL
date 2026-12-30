"""Validator for the orthogonal Procrustes task.

G must be an n x n orthogonal matrix minimising ||G A - B||_F.  With M = B A^T = U S V^T the optimum is
G* = U V^T (unique when M is nonsingular).  We require orthogonality and closeness to G*; when M is (numerically)
singular the optimum is not unique and we instead require tr(G^T M) to reach the optimal value sum(S).
"""
import numpy as np

ORTH_TOL = 1e-8
G_RTOL = 1e-7
OBJ_RTOL = 1e-10


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=np.float64)
    B = np.asarray(problem["B"], dtype=np.float64)
    if A.ndim != 2 or A.shape != B.shape or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "solution" not in solution:
        return False
    Gs = solution["solution"]
    if Gs is None or isinstance(Gs, (str, bytes, dict, set)):
        return False
    G = np.asarray(Gs)
    if G.dtype == object or G.dtype.kind not in "iuf":
        G = np.asarray(Gs, dtype=np.float64)
    G = np.asarray(G, dtype=np.float64)
    if G.shape != (n, n) or not np.all(np.isfinite(G)):
        return False
    if n == 0:
        return True

    orth_tol = ORTH_TOL * max(1.0, np.sqrt(n) / 10.0)
    if np.max(np.abs(G.T @ G - np.eye(n))) > orth_tol:
        return False
    if np.max(np.abs(G @ G.T - np.eye(n))) > orth_tol:
        return False

    M = B @ A.T
    U, S, Vt = np.linalg.svd(M)
    if S[0] == 0.0:
        return True  # A or B is zero: every orthogonal G is optimal
    G_ref = U @ Vt
    if S[-1] > 1e-8 * S[0]:
        # unique optimum: compare directly (allow for the conditioning of the polar factor)
        tol = max(G_RTOL, 1e-13 * S[0] / S[-1]) * np.sqrt(n)
        return float(np.linalg.norm(G - G_ref)) <= tol
    # (numerically) non-unique optimum: compare the objective  ||GA-B||^2 = ||A||^2+||B||^2-2 tr(G^T M)
    best = float(np.sum(S))
    val = float(np.sum(G * M))
    return val >= best - OBJ_RTOL * best
