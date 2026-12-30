import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["A"], dtype=float)
        n = matrix.shape[0]
        projection = np.asarray(solution["X"], dtype=float)
        if matrix.shape != (n, n) or projection.shape != (n, n):
            return False
        if not np.all(np.isfinite(projection)):
            return False
        projection_norm = max(float(np.linalg.norm(projection, ord="fro")), 1e-12)
        if np.linalg.norm(projection - projection.T, ord="fro") > 2e-6 * projection_norm:
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord=2)))
        if np.min(np.linalg.eigvalsh((projection + projection.T) * 0.5), initial=0.0) < -2e-6 * scale:
            return False
        values, vectors = np.linalg.eigh(matrix)
        expected = (vectors * np.maximum(values, 0.0)) @ vectors.T
        scale = float(np.linalg.norm(expected, ord="fro"))
        return bool(np.linalg.norm(projection - expected, ord="fro") <= 1e-6 * max(scale, 1e-12))
    except Exception:
        return False
