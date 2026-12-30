import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem["matrix"], dtype=float)
        factors = solution["LU"]
        P = np.asarray(factors["P"], dtype=float)
        L = np.asarray(factors["L"], dtype=float)
        U = np.asarray(factors["U"], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not all(np.all(np.isfinite(M)) for M in (P, L, U)):
            return False
        if not np.allclose(P, np.round(P), rtol=0.0, atol=1e-7):
            return False
        Pr = np.round(P)
        if not (np.all((Pr == 0) | (Pr == 1)) and np.all(Pr.sum(axis=0) == 1)
                and np.all(Pr.sum(axis=1) == 1)):
            return False
        if not np.allclose(L, np.tril(L), rtol=0.0, atol=1e-7):
            return False
        if not np.allclose(np.diag(L), 1.0, rtol=1e-7, atol=1e-8):
            return False
        if not np.allclose(U, np.triu(U), rtol=0.0, atol=1e-7 * max(1.0, np.max(np.abs(U), initial=0.0))):
            return False
        scale = max(1.0, float(np.linalg.norm(A)))
        return bool(np.allclose(A, P @ L @ U, rtol=2e-6, atol=2e-7 * scale))
    except Exception:
        return False
