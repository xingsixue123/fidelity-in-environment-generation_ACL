import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(problem, dict) or not isinstance(solution, dict):
            return False
        matrix = np.asarray(problem["A"], dtype=float)
        projection = np.asarray(solution["X"], dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or projection.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(projection)):
            return False
        if not np.allclose(matrix, matrix.T, rtol=1e-6, atol=1e-7):
            return False
        if not np.allclose(projection, projection.T, rtol=1e-6, atol=1e-7):
            return False
        residual = matrix - projection
        scale = max(1.0, float(np.linalg.norm(matrix)))
        if np.min(np.linalg.eigvalsh(0.5 * (projection + projection.T))) < -1e-7 * scale:
            return False
        if np.max(np.linalg.eigvalsh(0.5 * (residual + residual.T))) > 1e-7 * scale:
            return False
        if np.linalg.norm(projection @ residual) > 1e-5 * scale * scale:
            return False
        if np.linalg.norm(residual @ projection) > 1e-5 * scale * scale:
            return False
        return True
    except Exception:
        return False
