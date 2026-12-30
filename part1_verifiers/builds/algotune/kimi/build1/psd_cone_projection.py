import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["A"], dtype=float)
        projection = np.asarray(solution["X"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or projection.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(projection)):
            return False
        values, vectors = np.linalg.eigh(matrix)
        expected = (vectors * np.maximum(values, 0.0)) @ vectors.T
        scale = max(1.0, float(np.max(np.abs(expected))) if expected.size else 1.0)
        if not np.allclose(projection, projection.T, rtol=1e-8, atol=1e-9 * scale):
            return False
        return bool(np.allclose(projection, expected, rtol=1e-7, atol=1e-8 * scale))
    except Exception:
        return False
