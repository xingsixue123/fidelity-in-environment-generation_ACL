import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        values = np.asarray(solution[0])
        vectors = np.asarray(solution[1])
        n = matrix.shape[0]
        if values.shape != (n,) or vectors.shape != (n, n):
            return False
        if not np.isrealobj(values) or not np.isrealobj(vectors):
            return False
        values = values.astype(float)
        vectors = vectors.astype(float)
        if not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord=2)))
        expected = np.linalg.eigvalsh(matrix)[::-1]
        if not np.allclose(values, expected, rtol=1e-6, atol=1e-8 * scale):
            return False
        if np.any(np.diff(values) > 1e-9 * scale):
            return False
        if not np.allclose(vectors @ vectors.T, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        residual = vectors @ matrix.T - values[:, None] * vectors
        return bool(np.linalg.norm(residual) <= 1e-6 * scale * max(1, np.sqrt(n)))
    except BaseException:
        return False
