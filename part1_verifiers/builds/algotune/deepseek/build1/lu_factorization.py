import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, dict) or not isinstance(solution.get("LU"), dict):
            return False
        P = np.asarray(solution["LU"]["P"], dtype=float)
        L = np.asarray(solution["LU"]["L"], dtype=float)
        U = np.asarray(solution["LU"]["U"], dtype=float)
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not all(np.all(np.isfinite(x)) for x in (P, L, U)):
            return False
        scale = max(1.0, float(np.linalg.norm(A, ord="fro")))
        tol = 1e-7 * scale
        if not np.allclose(P.sum(axis=0), 1.0, atol=1e-8) or not np.allclose(P.sum(axis=1), 1.0, atol=1e-8):
            return False
        if np.any(np.abs(P - np.round(P)) > 1e-8) or np.any((P < -1e-8) | (P > 1 + 1e-8)):
            return False
        if np.any(np.abs(np.triu(L, 1)) > tol) or np.any(np.abs(np.diag(L) - 1.0) > 1e-7):
            return False
        if np.any(np.abs(np.tril(U, -1)) > tol):
            return False
        return np.allclose(A, P @ L @ U, rtol=1e-6, atol=1e-6 * scale)
    except Exception:
        return False
