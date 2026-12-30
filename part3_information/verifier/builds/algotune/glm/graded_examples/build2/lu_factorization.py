import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("LU"), dict):
            return False
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        n = matrix.shape[0]
        factors = solution["LU"]
        if not {"P", "L", "U"}.issubset(factors):
            return False
        P = np.asarray(factors["P"], dtype=float)
        L = np.asarray(factors["L"], dtype=float)
        U = np.asarray(factors["U"], dtype=float)
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not all(np.all(np.isfinite(x)) for x in (P, L, U)):
            return False
        if not np.all((np.abs(P) < 1e-9) | (np.abs(P - 1.0) < 1e-9)):
            return False
        if not np.allclose(P.sum(axis=0), 1.0, atol=1e-8) or not np.allclose(P.sum(axis=1), 1.0, atol=1e-8):
            return False
        upper_L = np.triu(L, 1)
        lower_U = np.tril(U, -1)
        if not np.allclose(np.diag(L), 1.0, rtol=1e-8, atol=1e-8):
            return False
        if not np.allclose(upper_L, 0.0, atol=1e-7) or not np.allclose(lower_U, 0.0, atol=1e-7):
            return False
        reconstructed = P @ L @ U
        return np.allclose(reconstructed, matrix, rtol=1e-6, atol=1e-7 * (1.0 + np.linalg.norm(matrix)))
    except Exception:
        return False
