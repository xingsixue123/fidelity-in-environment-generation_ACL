import numpy as np
from scipy.linalg import lu


def _array(value, dtype=float):
    array = np.asarray(value)
    return np.asarray(array, dtype=dtype)


def is_solution(problem, solution):
    try:
        if not isinstance(solution, dict) or not isinstance(solution.get("LU"), dict):
            return False
        A = _array(problem["matrix"])
        n = A.shape[0]
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.isfinite(A).all():
            return False
        factors = solution["LU"]
        P = _array(factors.get("P"))
        L = _array(factors.get("L"))
        U = _array(factors.get("U"))
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False
        if not np.isfinite(P).all() or not np.isfinite(L).all() or not np.isfinite(U).all():
            return False
        if not np.all((np.abs(P) <= 1e-8) | (np.abs(P - 1.0) <= 1e-8)):
            return False
        if not np.allclose(P.sum(axis=0), 1.0, rtol=1e-8, atol=1e-8) or not np.allclose(P.sum(axis=1), 1.0, rtol=1e-8, atol=1e-8):
            return False
        if not np.all(np.abs(np.triu(L, 1)) <= 1e-8) or not np.all(np.abs(np.tril(U, -1)) <= 1e-8):
            return False
        if not np.allclose(P @ L @ U, A, rtol=1e-6, atol=1e-6):
            return False
        return True
    except Exception:
        return False
