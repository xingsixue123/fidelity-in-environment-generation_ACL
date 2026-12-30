import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
            return False
        n = matrix.shape[0]
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        eigenvalues = np.asarray(solution[0], dtype=float)
        eigenvectors = np.asarray(solution[1], dtype=float)
        if eigenvalues.shape != (n,) or eigenvectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(eigenvalues)) or not np.all(np.isfinite(eigenvectors)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, ord=2)))
        if np.any(np.diff(eigenvalues) > 1e-8 * scale):
            return False
        if not np.allclose(eigenvectors @ eigenvectors.T, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        residual = matrix @ eigenvectors.T - eigenvectors.T * eigenvalues[None, :]
        return bool(np.linalg.norm(residual) <= 2e-6 * scale * max(1, np.sqrt(n)))
    except Exception:
        return False
