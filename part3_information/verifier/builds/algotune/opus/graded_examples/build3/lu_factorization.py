"""Validator for lu_factorization.

Accepted iff solution["LU"] holds P (an exact permutation matrix), L (lower triangular with unit diagonal),
U (upper triangular), all n x n and finite, with A = P @ L @ U to relative Frobenius error <= 1e-9
(relative to ||A||_F + ||L||_F ||U||_F, i.e. backward-stable accuracy).
"""
import numpy as np

_RECON_TOL = 1e-9
_STRUCT_TOL = 1e-12


def _mat(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        return None
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind not in "biuf" or a.shape != (n, n):
        return None
    a = a.astype(np.float64)
    if not np.all(np.isfinite(a)):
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
    if not isinstance(lu, dict) or not all(k in lu for k in ("P", "L", "U")):
        return False
    P, L, U = _mat(lu["P"], n), _mat(lu["L"], n), _mat(lu["U"], n)
    if P is None or L is None or U is None:
        return False
    if n == 0:
        return True

    # P: permutation matrix (entries exactly 0/1, one 1 per row and column)
    if not np.all((P == 0.0) | (P == 1.0)):
        return False
    if not (np.all(P.sum(axis=0) == 1.0) and np.all(P.sum(axis=1) == 1.0)):
        return False

    Lmax = max(1.0, float(np.max(np.abs(L))))
    Umax = max(1.0, float(np.max(np.abs(U))))
    # L: unit lower triangular
    if np.max(np.abs(np.triu(L, 1))) > _STRUCT_TOL * Lmax:
        return False
    if np.max(np.abs(np.diag(L) - 1.0)) > _STRUCT_TOL:
        return False
    # U: upper triangular
    if np.max(np.abs(np.tril(U, -1))) > _STRUCT_TOL * Umax:
        return False

    L = np.tril(L, -1) + np.eye(n)
    U = np.triu(U)
    R = P @ (L @ U) - A
    scale = np.linalg.norm(A) + np.linalg.norm(L) * np.linalg.norm(U)
    return bool(np.linalg.norm(R) <= _RECON_TOL * scale)


def is_solution(problem, solution) -> bool:
    try:
        return bool(_check(problem, solution))
    except Exception:
        return False
