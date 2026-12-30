"""Validator for the LU factorization task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        lu = solution["LU"]
        P = np.asarray(lu["P"], dtype=float)
        L = np.asarray(lu["L"], dtype=float)
        U = np.asarray(lu["U"], dtype=float)
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(L)) and np.all(np.isfinite(U))):
            return False

        scale = max(1.0, float(np.linalg.norm(A)))
        tol = 1e-6 * scale

        # P is a permutation matrix.
        if np.any(np.abs(P - np.round(P)) > 1e-8):
            return False
        P = np.round(P)
        if np.any(np.abs(P.sum(axis=0) - 1) > 1e-8) or np.any(np.abs(P.sum(axis=1) - 1) > 1e-8):
            return False

        # L unit lower triangular, U upper triangular.
        if np.max(np.abs(np.diag(L) - 1.0)) > 1e-8:
            return False
        if n > 1 and np.max(np.abs(np.triu(L, 1))) > tol:
            return False
        if n > 1 and np.max(np.abs(np.tril(U, -1))) > tol:
            return False

        if np.linalg.norm(A - P @ L @ U) > 1e-5 * scale:
            return False
        return True
    except Exception:
        return False
