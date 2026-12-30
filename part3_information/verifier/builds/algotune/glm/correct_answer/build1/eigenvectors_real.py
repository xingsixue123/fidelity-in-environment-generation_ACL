import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        values = np.asarray(solution[0], dtype=float)
        vectors = np.asarray(solution[1], dtype=float)
        n = matrix.shape[0]
        if values.shape != (n,) or vectors.shape != (n, n) or not np.all(np.isfinite(values)) or not np.all(np.isfinite(vectors)):
            return False
        if np.any(values[:-1] < values[1:] - 1e-8 * max(1.0, float(np.max(np.abs(values))))):
            return False
        gram = vectors @ vectors.T
        if not np.allclose(gram, np.eye(n), rtol=1e-6, atol=1e-6):
            return False
        matrix_norm = max(1.0, float(np.linalg.norm(matrix, 2)))
        for value, vector in zip(values, vectors):
            residual = matrix @ vector - value * vector
            if np.linalg.norm(residual) > 1e-5 * matrix_norm:
                return False
        return True
    except Exception:
        return False
