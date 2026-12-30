import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        values, vectors = solution
        values = np.asarray(values, dtype=float).ravel()
        vectors = np.asarray(vectors, dtype=float)
        n = matrix.shape[0]
        if matrix.ndim != 2 or matrix.shape != (n, n) or values.shape != (n,) or vectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False
        if np.any(values[:-1] < values[1:] - 1e-8 * max(1, np.max(np.abs(values)))):
            return False
        gram = vectors @ vectors.T
        if not np.allclose(gram, np.eye(n), atol=1e-7, rtol=1e-7):
            return False
        return np.max(np.abs(matrix @ vectors.T - vectors.T * values)) <= 1e-6 * max(1, np.max(np.abs(values)))
    except Exception:
        return False
