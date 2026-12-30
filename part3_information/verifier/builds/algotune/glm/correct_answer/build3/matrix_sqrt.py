import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem["matrix"], dtype=complex)
        root = np.asarray(solution["sqrtm"]["X"], dtype=complex)
    except Exception:
        return False

    try:
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or root.shape != matrix.shape:
            return False
        if not (np.isfinite(matrix).all() and np.isfinite(root).all()):
            return False
        scale = max(1.0, np.linalg.norm(matrix))
        residual = np.linalg.norm(root @ root - matrix) / scale
        if residual > 1e-6:
            return False
        eigenvalues = np.linalg.eigvals(root)
        tolerance = 1e-7 * max(1.0, np.linalg.norm(root, ord=2))
        return np.min(eigenvalues.real) >= -tolerance
    except Exception:
        return False
