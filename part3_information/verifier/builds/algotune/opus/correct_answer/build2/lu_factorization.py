"""Validator for the lu_factorization task.

Checks A = P @ L @ U with P a permutation matrix, L unit lower triangular and U upper triangular.
Any valid factorization is accepted (pivoting strategy is not prescribed).
"""
import numbers

import numpy as np

_STRUCT_TOL = 1e-12   # structural zeros / unit diagonal / 0-1 entries of P (relative to scale)
_RECON_TOL = 1e-8     # ||P L U - A||_F / ||A||_F


def _as_real_array(x):
    """Finite float64 ndarray built from purely numeric (non-string) data, else None."""
    if x is None or isinstance(x, (str, bytes, bytearray, dict, set, frozenset)):
        return None
    a = np.asarray(x)
    if a.dtype.kind in "biuf":
        a = a.astype(np.float64)
    elif a.dtype.kind == "O":
        for e in a.ravel():
            if not isinstance(e, numbers.Real):
                return None
        a = a.astype(np.float64)
    else:
        return None
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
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
    P = _as_real_array(lu["P"])
    L = _as_real_array(lu["L"])
    U = _as_real_array(lu["U"])
    if P is None or L is None or U is None:
        return False
    if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
        return False
    if n == 0:
        return True

    # P: permutation matrix (entries 0/1, exactly one 1 per row and per column)
    if np.any((np.abs(P) > _STRUCT_TOL) & (np.abs(P - 1.0) > _STRUCT_TOL)):
        return False
    Pb = np.abs(P - 1.0) <= _STRUCT_TOL
    if not (np.all(Pb.sum(axis=1) == 1) and np.all(Pb.sum(axis=0) == 1)):
        return False
    perm = np.argmax(Pb, axis=1)            # (P @ M)[i] = M[perm[i]]

    scaleA = max(float(np.max(np.abs(A))), 1.0)
    # L: unit lower triangular
    if np.max(np.abs(np.diag(L) - 1.0)) > _STRUCT_TOL:
        return False
    if np.max(np.abs(np.triu(L, 1)), initial=0.0) > _STRUCT_TOL * max(1.0, float(np.max(np.abs(L)))):
        return False
    # U: upper triangular
    if np.max(np.abs(np.tril(U, -1)), initial=0.0) > _STRUCT_TOL * max(scaleA, float(np.max(np.abs(U)))):
        return False

    # reconstruction A = P L U (use the exact triangular parts)
    LU = np.tril(L, -1) @ np.triu(U) + np.triu(U)
    R = LU[perm] - A
    normA = np.linalg.norm(A)
    if normA == 0.0:
        return bool(np.linalg.norm(R) == 0.0)
    return bool(np.linalg.norm(R) <= _RECON_TOL * normA)
