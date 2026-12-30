import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        size = matrix.shape[0]
        values = np.asarray(solution[0], dtype=float)
        vectors = np.asarray(solution[1], dtype=float)
        if values.shape != (size,) or vectors.shape != (size, size):
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord=2)))
        tolerance = 1e-7 * scale
        if np.any(values[1:] > values[:-1] + tolerance):
            return False
        if not np.allclose(vectors @ vectors.T, np.eye(size), rtol=1e-7, atol=1e-8):
            return False
        residuals = matrix @ vectors.T - vectors.T * values
        return bool(np.all(np.abs(residuals) <= 1e-8 + 1e-7 * scale))
    except Exception:
        return False
