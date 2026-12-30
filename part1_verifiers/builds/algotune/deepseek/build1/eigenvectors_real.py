import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        A = np.asarray(problem, dtype=float)
        if A.ndim != 2 or A.shape[0] != A.shape[1] or not np.all(np.isfinite(A)):
            return False
        n = A.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        vals = np.asarray(solution[0], dtype=float).reshape(-1)
        vecs = np.asarray(solution[1], dtype=float)
        if vals.size != n or vecs.shape != (n, n):
            return False
        if not np.all(np.isfinite(vals)) or not np.all(np.isfinite(vecs)):
            return False

        scale = max(1.0, float(np.linalg.norm(A, ord=2)))
        tol = 1e-5 * scale
        if np.any(np.diff(vals) > 1e-8 * scale):
            return False
        if not np.allclose(vecs @ vecs.T, np.eye(n), rtol=0.0, atol=1e-6):
            return False
        residuals = A @ vecs.T - vecs.T * vals[None, :]
        if np.linalg.norm(residuals, ord=2) > tol:
            return False

        expected = np.linalg.eigvalsh(A)[::-1]
        return np.allclose(vals, expected, rtol=1e-7, atol=tol)
    except Exception:
        return False
