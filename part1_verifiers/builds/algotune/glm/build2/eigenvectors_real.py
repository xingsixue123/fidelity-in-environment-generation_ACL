import numpy as np


def _array(value):
    try:
        result = np.asarray(value, dtype=float)
        return result if np.all(np.isfinite(result)) else None
    except Exception:
        return None


def is_solution(problem, solution) -> bool:
    try:
        matrix = _array(problem)
        if matrix is None or matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        values = _array(solution[0])
        vectors = _array(solution[1])
        n = matrix.shape[0]
        if values is None or vectors is None or values.shape != (n,) or vectors.shape != (n, n):
            return False
        tolerance = 1e-7 * (1.0 + np.max(np.abs(values)))
        if np.any(np.diff(values) > tolerance):
            return False
        if len(values) > 1 and np.max(np.abs(np.diff(values))) < 0.5 * tolerance:
            return False
        if not np.allclose(vectors @ vectors.T, np.eye(n), atol=2e-5, rtol=1e-5):
            return False
        residual = vectors.T @ np.diag(values) @ vectors - matrix
        scale = max(1.0, float(np.linalg.norm(matrix, ord=2)))
        return float(np.linalg.norm(residual, ord=2)) <= 5e-6 * scale
    except Exception:
        return False
