import numpy as np


def is_solution(problem, solution) -> bool:
    try:
        if not isinstance(solution, tuple) or len(solution) != 2:
            return False
        matrix = np.asarray(problem, dtype=float)
        if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not np.all(np.isfinite(matrix)):
            return False
        eigenvalues = np.asarray(solution[0], dtype=float)
        if eigenvalues.shape != (matrix.shape[0],) or not np.all(np.isfinite(eigenvalues)):
            return False
        if matrix.shape[0] > 1 and np.any(eigenvalues[:-1] < eigenvalues[1:] - 1e-6):
            return False
        eigenvector_values = solution[1]
        if not isinstance(eigenvector_values, list) or len(eigenvector_values) != matrix.shape[0]:
            return False
        if not all(isinstance(row, list) for row in eigenvector_values):
            return False
        eigenvectors = np.asarray(eigenvector_values, dtype=float)
        if eigenvectors.shape != matrix.shape or not np.all(np.isfinite(eigenvectors)):
            return False
        scale = max(1.0, float(np.linalg.norm(matrix, "fro")))
        if np.any(np.abs(np.linalg.norm(eigenvectors, axis=1) - 1.0) > 1e-6):
            return False
        if np.max(np.abs(eigenvectors @ eigenvectors.T - np.eye(matrix.shape[0]))) > 1e-6:
            return False
        residual = matrix @ eigenvectors.T - eigenvectors.T * eigenvalues[None, :]
        return float(np.linalg.norm(residual, "fro")) <= 1e-6 * scale
    except Exception:
        return False
