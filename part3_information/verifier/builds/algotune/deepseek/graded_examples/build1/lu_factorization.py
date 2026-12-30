"""Validator for the LU factorization task."""
import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict):
            return False
        lu = solution.get("LU")
        if not isinstance(lu, dict):
            return False
        P = np.asarray(lu.get("P"), dtype=float)
        L = np.asarray(lu.get("L"), dtype=float)
        U = np.asarray(lu.get("U"), dtype=float)
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(L)) and np.all(np.isfinite(U))):
            return False

        # P must be a permutation matrix.
        if np.max(np.abs(P @ P.T - np.eye(n))) > 1e-6:
            return False
        if np.max(np.abs(P @ np.ones(n) - np.ones(n))) > 1e-6:
            return False
        if np.max(np.minimum(np.abs(P), np.abs(P - 1.0))) > 1e-6:
            return False

        # L has unit diagonal and is lower triangular; U is upper triangular.
        if np.max(np.abs(np.diag(L) - 1.0)) > 1e-6:
            return False
        if n > 1 and np.max(np.abs(np.triu(L, 1))) > 1e-6:
            return False
        if n > 1 and np.max(np.abs(np.tril(U, -1))) > 1e-6:
            return False

        scale = max(1.0, float(np.linalg.norm(A)))
        if float(np.linalg.norm(A - P @ L @ U)) > 1e-6 * scale:
            return False
        return True
    except Exception:
        return False
