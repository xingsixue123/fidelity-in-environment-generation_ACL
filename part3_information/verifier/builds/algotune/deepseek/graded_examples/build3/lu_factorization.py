import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or "LU" not in solution:
            return False
        lu = solution["LU"]
        if not isinstance(lu, dict):
            return False
        P = np.asarray(lu["P"], dtype=float)
        L = np.asarray(lu["L"], dtype=float)
        U = np.asarray(lu["U"], dtype=float)
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not (np.all(np.isfinite(P)) and np.all(np.isfinite(L)) and np.all(np.isfinite(U))):
            return False

        scale = max(1.0, float(np.linalg.norm(A, "fro")))
        atol = 1e-8 * scale

        # P is a permutation matrix.
        if np.max(np.abs(P - np.round(P))) > atol:
            return False
        if not np.allclose(P.sum(axis=0), 1.0, atol=atol) or not np.allclose(P.sum(axis=1), 1.0, atol=atol):
            return False
        if np.any(np.abs(P) > 1.0 + atol):
            return False

        # L is unit lower triangular, U is upper triangular.
        if np.max(np.abs(np.triu(L, 1))) > atol:
            return False
        if np.max(np.abs(np.diag(L) - 1.0)) > atol:
            return False
        if np.max(np.abs(np.tril(U, -1))) > atol:
            return False

        # A = P L U.
        err = np.linalg.norm(A - P @ L @ U, "fro")
        return bool(err <= 1e-6 * scale)
    except Exception:
        return False
