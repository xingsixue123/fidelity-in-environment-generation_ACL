"""Validator for lu_factorization.

Solution {"LU": {"P", "L", "U"}} with three finite n x n matrices.  Checks: P is a permutation matrix (entries 0/1
within 1e-12, one 1 per row and column); L is lower triangular (entries above the diagonal |.| <= 1e-12 * scale)
with ones on the diagonal (within 1e-12); U is upper triangular (entries below the diagonal |.| <= 1e-12 * scale);
and A = P L U with ||P L U - A||_F <= 1e-7 * max(1, ||A||_F).  Pivoting strategy is not prescribed.
"""
import numpy as np

_STRUCT_TOL = 1e-12
_REC_TOL = 1e-7


def _mat(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "biuf":
        return None
    a = a.astype(float)
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "LU" not in solution:
        return False
    lu = solution["LU"]
    if not isinstance(lu, dict) or any(k not in lu for k in ("P", "L", "U")):
        return False
    P = _mat(lu["P"], n)
    L = _mat(lu["L"], n)
    U = _mat(lu["U"], n)
    if P is None or L is None or U is None:
        return False
    # permutation matrix
    Pr = np.round(P)
    if np.any(np.abs(P - Pr) > _STRUCT_TOL) or np.any((Pr != 0) & (Pr != 1)):
        return False
    if np.any(Pr.sum(axis=0) != 1) or np.any(Pr.sum(axis=1) != 1):
        return False
    scale = max(1.0, float(np.max(np.abs(A))) if n else 1.0)
    # unit lower triangular L
    if np.any(np.abs(np.triu(L, 1)) > _STRUCT_TOL * scale):
        return False
    if np.any(np.abs(np.diag(L) - 1.0) > _STRUCT_TOL):
        return False
    # upper triangular U
    if np.any(np.abs(np.tril(U, -1)) > _STRUCT_TOL * scale):
        return False
    R = P @ L @ U - A
    return float(np.linalg.norm(R)) <= _REC_TOL * max(1.0, float(np.linalg.norm(A)))


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
