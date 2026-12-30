import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        if not isinstance(solution, (tuple, list)) or len(solution) != 2:
            return False
        eigenvalues = np.asarray(solution[0], dtype=float)
        eigenvectors = np.asarray(solution[1], dtype=float)
        n = matrix.shape[0]
        if eigenvalues.shape != (n,) or eigenvectors.shape != (n, n):
            return False
        if not np.all(np.isfinite(eigenvalues)) or not np.all(np.isfinite(eigenvectors)):
            return False
        if n and np.any(eigenvalues[:-1] < eigenvalues[1:] - 1e-8 * (1.0 + np.abs(eigenvalues[:-1]))):
            return False
        if not np.allclose(eigenvectors @ eigenvectors.T, np.eye(n), rtol=1e-6, atol=1e-7):
            return False
        reconstructed = eigenvectors.T @ np.diag(eigenvalues) @ eigenvectors
        return np.allclose(reconstructed, matrix, rtol=1e-5, atol=1e-6 * (1.0 + np.linalg.norm(matrix)))
    except Exception:
        return False
