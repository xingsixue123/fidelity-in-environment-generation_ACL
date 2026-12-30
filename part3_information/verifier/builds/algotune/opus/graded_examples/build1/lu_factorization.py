"""Validator for lu_factorization.

solution = {"LU": {"P": P, "L": L, "U": U}}, all n x n, finite. Accept iff
  * P is a permutation matrix (entries within 1e-7 of 0/1, the rounded matrix has exactly one 1
    per row and column),
  * L is unit lower triangular (|L_ii - 1| <= 1e-7, strictly-upper entries <= 1e-7 * max(1, max|L|)),
  * U is upper triangular (strictly-lower entries <= 1e-7 * max(1, max|U|)),
  * ||P L U - A||_F <= 1e-7 * ||A||_F   (convention A = P L U exactly as in the description).
"""
import numpy as np

_TOL = 1e-7


def _mat(obj, n):
    try:
        if obj is None or isinstance(obj, (str, bytes, dict)):
            return None
        a = np.asarray(obj)
    except Exception:
        return None
    if a.dtype.kind not in "biuf" or a.shape != (n, n):
        return None
    a = a.astype(float)
    if not np.all(np.isfinite(a)):
        return None
    return a


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "LU" not in solution:
            return False
        lu = solution["LU"]
        if not isinstance(lu, dict) or not all(k in lu for k in ("P", "L", "U")):
            return False
        P = _mat(lu["P"], n)
        L = _mat(lu["L"], n)
        U = _mat(lu["U"], n)
        if P is None or L is None or U is None:
            return False
        Pr = np.round(P)
        if np.any(np.abs(P - Pr) > _TOL) or np.any((Pr != 0) & (Pr != 1)):
            return False
        if np.any(Pr.sum(axis=0) != 1) or np.any(Pr.sum(axis=1) != 1):
            return False
        if np.any(np.abs(np.diag(L) - 1.0) > _TOL):
            return False
        if np.any(np.abs(np.triu(L, 1)) > _TOL * max(1.0, float(np.max(np.abs(L))))):
            return False
        if np.any(np.abs(np.tril(U, -1)) > _TOL * max(1.0, float(np.max(np.abs(U))))):
            return False
        LU = L @ U
        if np.max(np.abs(P - Pr)) == 0.0:
            # exact permutation matrix: (P @ LU)[i] = LU[j] where P[i, j] = 1
            PLU = LU[np.argmax(Pr, axis=1)]
        else:
            PLU = P @ LU
        R = PLU - A
        if not np.all(np.isfinite(R)):
            return False
        res = float(np.sqrt(np.sum(R * R)))
        nA = float(np.sqrt(np.sum(A * A)))
        return bool(res <= _TOL * max(nA, 1e-300))
    except Exception:
        return False
