"""Validator for lu_factorization.

solution = {"LU": {"P": ..., "L": ..., "U": ...}} with A = P @ L @ U, P a permutation matrix (0/1 entries, one 1 per row
and column), L lower triangular with unit diagonal, U upper triangular. The triangular parts must really be zero (tiny
rounding noise 1e-9 tolerated) and the reconstruction error must be at rounding level (||A - PLU||_F <= 1e-9 ||A||_F).
Any valid factorization is accepted (any pivoting strategy).
"""
import numpy as np

_TRI_TOL = 1e-9
_REC_TOL = 1e-9


def _mat(x, n):
    if isinstance(x, (str, bytes, dict)) or x is None:
        raise ValueError
    a = np.asarray(x)
    if a.dtype == object or a.dtype.kind in "USV":
        raise ValueError
    if a.dtype.kind == "c":
        if np.any(a.imag != 0):
            raise ValueError
        a = a.real
    a = a.astype(float)
    if a.shape != (n, n) or not np.all(np.isfinite(a)):
        raise ValueError
    return a


def _check(problem, solution):
    A = np.asarray(problem["matrix"], dtype=float)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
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

    # permutation matrix
    if np.any((P != 0) & (P != 1)):
        return False
    if not (np.all(P.sum(axis=0) == 1) and np.all(P.sum(axis=1) == 1)):
        return False
    # L unit lower triangular
    if np.max(np.abs(np.diag(L) - 1.0), initial=0.0) > _TRI_TOL:
        return False
    if n > 1 and np.max(np.abs(np.triu(L, 1))) > _TRI_TOL:
        return False
    # U upper triangular
    uscale = max(1.0, float(np.max(np.abs(U), initial=0.0)))
    if n > 1 and np.max(np.abs(np.tril(U, -1))) > _TRI_TOL * uscale:
        return False
    # reconstruction
    R = P @ L @ U
    na = float(np.linalg.norm(A))
    if not np.linalg.norm(R - A) <= _REC_TOL * max(na, 1e-300) + 1e-300:
        return False
    return True


def is_solution(problem, solution) -> bool:
    try:
        try:
            from threadpoolctl import threadpool_limits
        except Exception:
            threadpool_limits = None
        if threadpool_limits is None:
            return bool(_check(problem, solution))
        with threadpool_limits(limits=1):  # multi-threaded BLAS/LAPACK is pathologically slow for these sizes
            return bool(_check(problem, solution))
    except Exception:
        return False
