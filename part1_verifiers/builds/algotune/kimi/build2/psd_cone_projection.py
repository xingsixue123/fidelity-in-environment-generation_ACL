import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["A"], dtype=float)
        projection = np.asarray(solution["X"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        if projection.shape != matrix.shape or not np.all(np.isfinite(projection)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix)))
        if not np.allclose(projection, projection.T, rtol=1e-7, atol=1e-8 * scale):
            return False
        symmetric = (projection + projection.T) / 2
        if np.linalg.eigvalsh(symmetric).min(initial=0.0) < -1e-7 * scale:
            return False
        values, vectors = np.linalg.eigh((matrix + matrix.T) / 2)
        expected = (vectors * np.maximum(values, 0)) @ vectors.T
        return bool(np.allclose(projection, expected, rtol=1e-6, atol=1e-8 * scale))
    except BaseException:
        return False
