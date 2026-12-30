import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        factorization = solution["LU"]
        P = np.asarray(factorization["P"], dtype=float)
        L = np.asarray(factorization["L"], dtype=float)
        U = np.asarray(factorization["U"], dtype=float)
        n = A.shape[0]
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if (
            np.any(P < 0)
            or not np.allclose(P @ P.T, np.eye(n), atol=1e-7)
            or not np.allclose(np.sort(P.sum(axis=0)), 1)
            or not np.allclose(np.sort(P.sum(axis=1)), 1)
        ):
            return False
        lower = np.tril(L, -1)
        upper = np.triu(U, 1)
        if not np.allclose(L, lower + np.eye(n), atol=1e-7) or not np.allclose(U, upper + np.diag(np.diag(U)), atol=1e-7):
            return False
        if np.max(np.abs(np.diag(L) - 1)) > 1e-7:
            return False
        scale = max(1.0, float(np.linalg.norm(A, ord=np.inf)))
        return bool(np.max(np.abs(P @ L @ U - A)) <= 1e-6 * scale)
    except Exception:
        return False
