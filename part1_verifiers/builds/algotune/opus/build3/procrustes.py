"""Validator for the procrustes task.

Accepted: {"solution": G} with G an n x n finite real matrix such that
  * G is orthogonal: max |G^T G - I| <= 1e-8,
  * G attains the optimum: with M = B A^T = U S V^T the optimum is G* = U V^T (unique for nonsingular M) and
      - trace(G^T M) >= sum(S) * (1 - 1e-12)       (objective ||GA-B||_F^2 optimal to ~1e-12 relative), and
      - ||G - G*||_F <= 1e-8 sqrt(n) + 2 n eps sigma_1 / (sigma_{n-1} + sigma_n)
        (the second term is the forward-error bound of a backward-stable method; it only matters for
        ill-conditioned M and becomes vacuous when the optimum is not unique).
"""
import numpy as np

ORTH_TOL = 1e-8
DIST_TOL = 1e-8
OBJ_TOL = 1e-12
EPS = np.finfo(np.float64).eps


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
        a = a.astype(np.complex128)
    if a.dtype.kind == "c":
        if a.size and not np.all(np.abs(a.imag) <= 1e-12 * max(1.0, float(np.max(np.abs(a.real))))):
            return None
        a = a.real
    if a.dtype.kind not in "biuf":
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["A"], dtype=np.float64)
    B = np.asarray(problem["B"], dtype=np.float64)
    if A.ndim != 2 or A.shape != B.shape:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "solution" not in solution:
        return False
    G = _real_array(solution["solution"])
    if G is None or G.shape != (n, n):
        return False
    if n == 0:
        return True
    E = G.T @ G
    E[np.diag_indices(n)] -= 1.0
    if np.max(np.abs(E)) > ORTH_TOL:
        return False
    M = B @ A.T
    U, s, Vt = np.linalg.svd(M)
    total = float(np.sum(s))
    if total == 0.0:
        return True  # M = 0: every orthogonal G is optimal
    val = float(np.sum(G * M))
    if val < total - OBJ_TOL * total:
        return False
    gap = float(s[-1] + (s[-2] if n > 1 else s[-1]))
    if gap <= 0.0:
        return True  # optimum not unique; objective check above decides
    tol = DIST_TOL * np.sqrt(n) + 2.0 * n * EPS * float(s[0]) / gap
    Gs = U @ Vt
    return bool(np.linalg.norm(G - Gs) <= tol)
