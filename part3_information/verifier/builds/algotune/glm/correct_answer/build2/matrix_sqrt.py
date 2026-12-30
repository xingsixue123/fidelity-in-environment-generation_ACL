import numpy as np
import scipy.linalg


def is_solution(problem, solution):
    try:
        matrix = np.asarray(problem["matrix"], dtype=np.complex128)
        root = np.asarray(solution["sqrtm"]["X"], dtype=np.complex128)
        if root.shape != matrix.shape:
            return False
        if not np.all(np.isfinite(root)):
            return False
        residual = root @ root - matrix
        scale = max(1.0, np.linalg.norm(matrix, ord=np.inf))
        if np.linalg.norm(residual, ord=np.inf) > 1e-7 * scale:
            return False
        return np.linalg.eigvals(root).real.min() >= -1e-7 * max(
            1.0, np.linalg.norm(root, ord=np.inf)
        )
    except Exception:
        return False

