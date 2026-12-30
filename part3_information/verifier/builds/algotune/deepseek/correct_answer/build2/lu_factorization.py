import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]

        lu = solution["LU"]
        p = np.asarray(lu["P"], dtype=float)
        l = np.asarray(lu["L"], dtype=float)
        u = np.asarray(lu["U"], dtype=float)
        if p.shape != (n, n) or l.shape != (n, n) or u.shape != (n, n):
            return False
        if not (np.all(np.isfinite(p)) and np.all(np.isfinite(l)) and np.all(np.isfinite(u))):
            return False

        scale = max(1.0, float(np.linalg.norm(matrix, ord=np.inf)))
        atol = 1e-7 * scale
        if not np.allclose(p, np.rint(p), rtol=1e-8, atol=atol):
            return False
        if np.any(p < -atol) or np.any(p > 1.0 + atol):
            return False
        if not np.allclose(p.sum(axis=0), 1.0, rtol=1e-8, atol=atol):
            return False
        if not np.allclose(p.sum(axis=1), 1.0, rtol=1e-8, atol=atol):
            return False

        if not np.allclose(np.triu(l, 1), 0.0, rtol=0.0, atol=atol):
            return False
        if not np.allclose(np.diag(l), 1.0, rtol=1e-8, atol=atol):
            return False
        if not np.allclose(np.tril(u, -1), 0.0, rtol=0.0, atol=atol):
            return False
        if not np.allclose(p @ l @ u, matrix, rtol=1e-6, atol=atol):
            return False
        return True
    except Exception:
        return False
