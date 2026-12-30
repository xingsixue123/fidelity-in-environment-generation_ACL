"""Validator for lu_factorization.

solution = {'LU': {'P': ..., 'L': ..., 'U': ...}} with n x n real matrices. Accepted iff
  * P is a permutation matrix (entries within 1e-9 of 0/1, exactly one 1 per row and per column);
  * L is unit lower triangular and U is upper triangular (entries above/below the diagonal <= 1e-10 * max(1,|A|max),
    diag(L) == 1 within 1e-10);
  * ||A - P L U||_F <= 1e-8 * ||A||_F  (so a float32-quality or unpivoted-and-unstable factorisation is rejected).
No particular pivoting strategy is demanded (any valid P is accepted).
"""
import numpy as np


def _mat(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            raise ValueError
        a = a.real
    if a.dtype == object or a.dtype.kind not in "fiu":
        raise ValueError
    a = a.astype(float)
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def is_solution(problem, solution):
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or not isinstance(solution.get("LU"), dict):
            return False
        lu = solution["LU"]
        P, L, U = (_mat(lu[k], n) for k in ("P", "L", "U"))
        Pr = np.rint(P)
        if np.max(np.abs(P - Pr)) > 1e-9 or Pr.min() < 0 or Pr.max() > 1:
            return False
        if np.any(Pr.sum(axis=0) != 1) or np.any(Pr.sum(axis=1) != 1):
            return False
        sc = max(1.0, float(np.max(np.abs(A))))
        tol = 1e-10 * sc
        if np.max(np.abs(np.triu(L, 1)), initial=0.0) > 1e-10 or np.max(np.abs(np.diag(L) - 1.0)) > 1e-10:
            return False
        if np.max(np.abs(np.tril(U, -1)), initial=0.0) > tol:
            return False
        res = np.linalg.norm(A - Pr @ L @ U)
        return bool(res <= 1e-8 * max(np.linalg.norm(A), 1e-300))
    except Exception:
        return False
