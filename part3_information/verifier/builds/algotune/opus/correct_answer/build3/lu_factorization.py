"""Validator for the lu_factorization task.

A = P L U with P a permutation matrix, L unit lower triangular, U upper triangular.
Any valid factorization (any pivoting strategy) is accepted if it reconstructs A to
near machine accuracy.
"""
import numpy as np


def _real_matrix(x, shape):
    if x is None or isinstance(x, (str, bytes, dict, set)):
        return None
    a0 = np.asarray(x)
    if a0.dtype.kind not in "iuf":
        return None
    a = np.array(a0, dtype=np.float64)
    if a.shape != shape or not np.all(np.isfinite(a)):
        return None
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1]:
        return False
    n = A.shape[0]
    if not isinstance(solution, dict) or "LU" not in solution:
        return False
    lu = solution["LU"]
    if not isinstance(lu, dict):
        return False
    if not all(k in lu for k in ("P", "L", "U")):
        return False
    P = _real_matrix(lu["P"], (n, n))
    L = _real_matrix(lu["L"], (n, n))
    U = _real_matrix(lu["U"], (n, n))
    if P is None or L is None or U is None:
        return False
    if n == 0:
        return True

    # P: permutation matrix (entries 0/1, one 1 per row and per column).
    Pr = np.rint(P)
    if np.max(np.abs(P - Pr)) > 1e-12:
        return False
    if not np.all((Pr == 0) | (Pr == 1)):
        return False
    if not (np.all(Pr.sum(axis=0) == 1) and np.all(Pr.sum(axis=1) == 1)):
        return False

    scaleA = max(np.max(np.abs(A)), 1e-300)
    # L: unit lower triangular.
    if np.max(np.abs(np.diag(L) - 1.0)) > 1e-12:
        return False
    if n > 1:
        if np.max(np.abs(np.triu(L, 1))) > 1e-12 * max(1.0, np.max(np.abs(L))):
            return False
        # U: upper triangular.
        if np.max(np.abs(np.tril(U, -1))) > 1e-12 * max(scaleA, np.max(np.abs(U))):
            return False
    Lc = np.tril(L, -1) + np.eye(n)
    Uc = np.triu(U)

    # Reconstruction: backward error relative to |P||L||U| (standard LU error bound).
    R = Pr @ (Lc @ Uc)
    err = np.linalg.norm(R - A)
    normA = np.linalg.norm(A)
    bound = np.linalg.norm(np.abs(Lc) @ np.abs(Uc))
    tol = 1e-10 * max(normA, 1e-300) + 1e-12 * n * bound
    if not np.isfinite(err) or err > tol:
        return False
    # Also absolute relative check against A, so huge growth factors cannot hide garbage.
    if err > 1e-8 * max(normA, 1e-300):
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
