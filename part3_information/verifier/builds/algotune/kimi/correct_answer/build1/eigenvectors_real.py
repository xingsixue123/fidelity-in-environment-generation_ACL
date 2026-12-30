import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        A = np.asarray(problem, dtype=float)
        values = np.asarray(solution[0], dtype=float)
        vectors = np.asarray(solution[1], dtype=float)
        n = A.shape[0]
        if A.shape != (n, n) or values.shape != (n,) or vectors.shape != (n, n):
            return False
        if not (np.all(np.isfinite(values)) and np.all(np.isfinite(vectors))):
            return False
        scale = max(1.0, float(np.linalg.norm(A, ord=2)))
        if np.any(np.diff(values) > 1e-7 * scale):
            return False
        residual = A @ vectors.T - vectors.T * values[None, :]
        if np.linalg.norm(residual) > 2e-6 * scale * max(1, n):
            return False
        gram = vectors @ vectors.T
        return bool(np.allclose(gram, np.eye(n), rtol=2e-6, atol=2e-7))
    except Exception:
        return False
