import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        values, vectors = solution
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]
        if not np.isfinite(matrix).all():
            return False
        values = np.asarray(values, dtype=float)
        vectors = np.asarray(vectors, dtype=float)
        if values.shape != (n,) or vectors.shape != (n, n):
            return False
        if not (np.isfinite(values).all() and np.isfinite(vectors).all()):
            return False
        if np.any(values[:-1] < values[1:] - 1e-9 * (1.0 + np.abs(values[:-1]))):
            return False
        if np.max(np.abs(vectors @ vectors.T - np.eye(n))) > 1e-6:
            return False
        residual = matrix @ vectors.T - vectors.T * values[None, :]
        scale = max(1.0, np.linalg.norm(matrix))
        return np.linalg.norm(residual) <= 1e-6 * scale
    except Exception:
        return False
