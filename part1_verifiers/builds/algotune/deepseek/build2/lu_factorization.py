import numpy as np


def _square(value):
    arr = np.asarray(value, dtype=float)
    if arr.ndim != 2 or arr.shape[0] != arr.shape[1] or not np.all(np.isfinite(arr)):
        return None
    return arr


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        A = _square(problem["matrix"])
        if A is None:
            return False
        lu = solution.get("LU")
        if not isinstance(lu, dict):
            return False
        P = _square(lu.get("P"))
        L = _square(lu.get("L"))
        U = _square(lu.get("U"))
        if P is None or L is None or U is None:
            return False
        n = A.shape[0]
        if P.shape != (n, n) or L.shape != (n, n) or U.shape != (n, n):
            return False

        scale = max(1.0, float(np.linalg.norm(A, ord=np.inf)))
        tol = 1e-7 * scale
        if np.any((np.abs(P) > 1e-8) & (np.abs(P - 1.0) > 1e-8)):
            return False
        Pn = np.rint(P).astype(int)
        if not np.allclose(P, Pn, rtol=0.0, atol=1e-8):
            return False
        if np.any(Pn < 0) or np.any(Pn > 1):
            return False
        if np.any(Pn.sum(axis=0) != 1) or np.any(Pn.sum(axis=1) != 1):
            return False

        if not np.allclose(np.diag(L), np.ones(n), rtol=0.0, atol=1e-7):
            return False
        if n > 1:
            if np.any(np.abs(np.triu(L, k=1)) > tol):
                return False
            if np.any(np.abs(np.tril(U, k=-1)) > tol):
                return False
        if not np.allclose(P @ L @ U, A, rtol=1e-6, atol=1e-7 * scale):
            return False
        return True
    except Exception:
        return False
