"""Validator for the lu_factorization task.

Accepts any factorisation A = P @ L @ U where P is an exact permutation matrix, L is lower triangular with a unit
diagonal and U is upper triangular (pivoting strategy is free; only the product has to reproduce A).
"""
import numpy as np

RECON_RTOL = 1e-8   # ||P L U - A||_F <= RECON_RTOL * ||A||_F (+ tiny absolute)
TRI_RTOL = 1e-12    # entries that must be zero may deviate by this much (relative to the factor's scale)


def _real_matrix(x, n):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    try:
        arr = np.asarray(x)
        if arr.dtype == object or arr.dtype.kind not in "biuf":
            arr = np.asarray(x, dtype=np.float64)
        arr = np.asarray(arr, dtype=np.float64)
    except Exception:
        return None
    if arr.shape != (n, n) or not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return _check(problem, solution)
    except Exception:
        return False


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "LU" not in solution:
        return False
    lu = solution["LU"]
    if not isinstance(lu, dict) or not all(k in lu for k in ("P", "L", "U")):
        return False
    P = _real_matrix(lu["P"], n)
    L = _real_matrix(lu["L"], n)
    U = _real_matrix(lu["U"], n)
    if P is None or L is None or U is None:
        return False
    if n == 0:
        return True

    # P: exact permutation matrix (entries 0/1, one 1 per row and per column)
    if not np.all((P == 0.0) | (P == 1.0)):
        return False
    if not (np.all(P.sum(axis=0) == 1.0) and np.all(P.sum(axis=1) == 1.0)):
        return False

    # L: unit lower triangular
    l_scale = max(1.0, float(np.max(np.abs(L))))
    if np.max(np.abs(np.diag(L) - 1.0)) > 1e-12:
        return False
    if np.max(np.abs(np.triu(L, 1)), initial=0.0) > TRI_RTOL * l_scale:
        return False

    # U: upper triangular
    u_scale = max(float(np.max(np.abs(U))), 1e-300)
    if np.max(np.abs(np.tril(U, -1)), initial=0.0) > TRI_RTOL * u_scale:
        return False

    # Reconstruction A = P L U (use the exactly-triangular parts so stray tiny entries cannot matter)
    Lc = np.tril(L, -1) + np.eye(n)
    Uc = np.triu(U)
    recon = P @ (Lc @ Uc)
    a_norm = float(np.linalg.norm(A))
    err = float(np.linalg.norm(recon - A))
    if not np.isfinite(err):
        return False
    if err > RECON_RTOL * a_norm + 1e-300:
        return False
    # also with the matrices exactly as returned
    err2 = float(np.linalg.norm(P @ (L @ U) - A))
    if not np.isfinite(err2) or err2 > RECON_RTOL * a_norm + 1e-300:
        return False
    return True
