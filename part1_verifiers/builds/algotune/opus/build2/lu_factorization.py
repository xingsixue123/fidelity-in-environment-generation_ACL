"""Validator for the lu_factorization task.

Solution: {"LU": {"P": P, "L": L, "U": U}} with A = P @ L @ U, P a permutation matrix, L unit lower
triangular, U upper triangular (all n x n).
"""
import numbers

import numpy as np

RESIDUAL_RTOL = 1e-7    # ||P L U - A||_F <= RESIDUAL_RTOL * ||A||_F
STRUCT_RTOL = 1e-7      # off-triangle mass must be negligible
DIAG_TOL = 1e-9         # |diag(L) - 1|
PERM_TOL = 1e-9         # entries of P must be 0/1 up to this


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
    if kind == "b":
        return a.astype(np.float64)
    if kind == "O":
        for e in a.ravel():
            if not isinstance(e, (numbers.Real, np.integer, np.floating, np.bool_)):
                return None
        try:
            return a.astype(np.float64)
        except Exception:
            return None
    return None


def _check(problem, solution):
    A = _real_array(problem["matrix"])
    if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "LU" not in solution:
        return False
    lu = solution["LU"]
    if not isinstance(lu, dict):
        return False
    for key in ("P", "L", "U"):
        if key not in lu:
            return False
    P = _real_array(lu["P"])
    L = _real_array(lu["L"])
    U = _real_array(lu["U"])
    if P is None or L is None or U is None:
        return False
    if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
        return False
    if not (np.all(np.isfinite(P)) and np.all(np.isfinite(L)) and np.all(np.isfinite(U))):
        return False
    if n == 0:
        return True

    # P: permutation matrix
    Pr = np.rint(P)
    if np.max(np.abs(P - Pr)) > PERM_TOL:
        return False
    if np.any((Pr != 0.0) & (Pr != 1.0)):
        return False
    if np.any(Pr.sum(axis=0) != 1.0) or np.any(Pr.sum(axis=1) != 1.0):
        return False

    # L: unit lower triangular; U: upper triangular
    if np.max(np.abs(np.diag(L) - 1.0)) > DIAG_TOL:
        return False
    normA = float(np.linalg.norm(A))
    if np.linalg.norm(np.triu(L, 1)) > STRUCT_RTOL * max(1.0, float(np.linalg.norm(L))):
        return False
    if np.linalg.norm(np.tril(U, -1)) > STRUCT_RTOL * max(normA, float(np.linalg.norm(U))):
        return False

    # A = P L U
    R = Pr @ (L @ U) - A
    if not (np.linalg.norm(R) <= RESIDUAL_RTOL * normA):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        with np.errstate(all="ignore"):
            return bool(_check(problem, solution))
    except Exception:
        return False
