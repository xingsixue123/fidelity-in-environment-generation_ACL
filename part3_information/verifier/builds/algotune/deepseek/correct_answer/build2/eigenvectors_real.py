import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False

        values = np.asarray(solution[0], dtype=float)
        vectors = np.asarray(solution[1], dtype=float)
        if values.size != n or vectors.shape != (n, n):
            return False
        values = values.reshape(-1)
        if not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False

        value_scale = max(1.0, float(np.max(np.abs(values))))
        if np.any(np.diff(values) > 1e-7 * value_scale):
            return False

        identity = np.eye(n)
        if not np.allclose(vectors @ vectors.T, identity, rtol=1e-6, atol=1e-6):
            return False
        if not np.allclose(vectors.T @ vectors, identity, rtol=1e-6, atol=1e-6):
            return False

        residual = matrix @ vectors.T - vectors.T * values.reshape(1, -1)
        scale = max(1.0, float(np.linalg.norm(matrix)), float(np.max(np.abs(values))))
        if np.linalg.norm(residual) > 1e-6 * scale:
            return False
        return True
    except Exception:
        return False
