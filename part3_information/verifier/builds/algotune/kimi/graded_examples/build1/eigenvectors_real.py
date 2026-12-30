import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        matrix = np.asarray(problem, dtype=float)
        values = np.asarray(solution[0], dtype=float)
        vectors = np.asarray(solution[1], dtype=float)
        n = matrix.shape[0]
        if matrix.shape != (n, n) or values.shape != (n,) or vectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False
        scale = 1.0 + np.max(np.abs(values), initial=0.0)
        if np.any(np.diff(values) > 1e-8 * scale):
            return False
        if not np.allclose(vectors @ vectors.T, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        residual = vectors @ matrix - values[:, None] * vectors
        row_scale = 1.0 + np.abs(values) + np.linalg.norm(matrix, axis=1)
        return bool(np.all(np.linalg.norm(residual, axis=1) <= 1e-6 * row_scale))
    except Exception:
        return False
