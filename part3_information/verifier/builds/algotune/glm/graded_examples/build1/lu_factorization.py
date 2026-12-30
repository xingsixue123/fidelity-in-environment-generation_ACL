import numpy as np


def _matrix(value, shape):
    try:
        out = np.asarray(value, dtype=float)
        return out if out.shape == shape and np.all(np.isfinite(out)) else None
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        A = _matrix(problem["matrix"], problem["matrix"].shape)
        if A is None or A.ndim != 2 or A.shape[0] != A.shape[1]:
            return False
        factorization = solution["LU"]
        n = A.shape[0]
        P = _matrix(factorization["P"], (n, n))
        L = _matrix(factorization["L"], (n, n))
        U = _matrix(factorization["U"], (n, n))
        if P is None or L is None or U is None:
            return False
        if not np.allclose(P @ P.T, np.eye(n), atol=1e-8) or np.max(np.abs(P)) > 1 + 1e-8:
            return False
        if np.max(np.abs(np.diag(L) - 1)) > 1e-8 or np.max(np.abs(np.triu(L, 1))) > 1e-8:
            return False
        if np.max(np.abs(np.tril(U, -1))) > 1e-8:
            return False
        scale = max(1.0, float(np.max(np.abs(A))))
        return np.max(np.abs(P @ L @ U - A)) <= 1e-6 * scale
    except Exception:
        return False
